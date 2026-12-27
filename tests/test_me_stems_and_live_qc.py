"""Wave 6D Verification Suite: 48 kHz 24-bit Dubbing M&E Stems & Live Delivery QC Gate.

Covers:
  1. End-to-end `audio_master.export_dubbing_stems()` with real synthetic WAVs
     (narration, music bed, procedural SFX timeline) and real `ffprobe` verification
     (`pcm_s24le`, `48000` Hz, `2` channels, exact duration parity, non-silent M&E & SFX
     buses, zero narration bleed into M&E stem, `stems_manifest.json` SHA-256 checksums,
     path-traversal & out-of-range gain rejection, and `finalize_master` integration).
  2. Offline `qc_local.check_live_delivery_readiness()` & `--audit-deliver` CLI gate
     against both a clean synthetic `dist/` + `plan/` tree (100% pass) and broken
     fixtures triggering every individual failure mode.
  3. AST enforcement of explicit `timeout=` on 100% of `subprocess.run` calls in
     `audio_master.py` and `qc_local.py`, plus preservation of the 5-key `QUALITY_WEIGHTS`.

Run via: pytest -v tests/test_me_stems_and_live_qc.py
"""
from __future__ import annotations

import ast
import hashlib
import json
import math
import struct
import subprocess
import sys
import wave
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import audio_master  # noqa: E402
from pipeline import qc_local  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers: Real Synthetic WAV Generation & Audio Energy Measurement
# ---------------------------------------------------------------------------

def _write_sine_wav(
    path: Path,
    *,
    freq_hz: float = 440.0,
    duration_s: float = 2.0,
    sample_rate: int = 48000,
    channels: int = 2,
    sampwidth: int = 2,
    amplitude: float = 0.25,
) -> Path:
    """Write a valid PCM WAV sine tone using Python stdlib (`wave`, `struct`, `math`)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    n_frames = int(round(sample_rate * duration_s))
    max_val = (1 << (sampwidth * 8 - 1)) - 1
    buf = bytearray()
    for i in range(n_frames):
        s = amplitude * math.sin(2.0 * math.pi * freq_hz * (i / sample_rate))
        iv = max(-max_val, min(max_val, int(round(s * max_val))))
        if sampwidth == 2:
            frame = struct.pack("<h", iv) * channels
        elif sampwidth == 3:
            raw3 = iv.to_bytes(3, byteorder="little", signed=True)
            frame = raw3 * channels
        else:
            raise ValueError(f"Unsupported sampwidth: {sampwidth}")
        buf.extend(frame)

    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sampwidth)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(buf))
    return path


def _measure_wav_peak_and_rms(wav_path: Path) -> tuple[float, float]:
    """Decode WAV to 32-bit float via ffmpeg and return `(peak, rms)` in [0.0, 1.0]."""
    res = subprocess.run(
        [
            "ffmpeg", "-v", "error",
            "-i", str(wav_path),
            "-f", "f32le", "-acodec", "pcm_f32le", "-",
        ],
        capture_output=True,
        check=True,
        timeout=30,
    )
    raw = res.stdout
    n = len(raw) // 4
    if n == 0:
        return 0.0, 0.0
    samples = struct.unpack(f"<{n}f", raw[: n * 4])
    peak = max(abs(x) for x in samples)
    rms = math.sqrt(sum(x * x for x in samples) / n)
    return peak, rms


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---------------------------------------------------------------------------
# 1. `audio_master.export_dubbing_stems()` End-to-End & Security Tests
# ---------------------------------------------------------------------------

def test_export_dubbing_stems_end_to_end_ffprobe_and_manifest(tmp_path: Path):
    voice_wav = _write_sine_wav(
        tmp_path / "voice.wav", freq_hz=330.0, duration_s=2.4, sample_rate=44100, channels=1, amplitude=0.22
    )
    music_wav = _write_sine_wav(
        tmp_path / "music_bed.wav", freq_hz=185.0, duration_s=1.2, sample_rate=48000, channels=2, amplitude=0.35
    )

    sfx_dir = tmp_path / "sfx"
    tl_payload, tl_path = audio_master.build_sfx_timeline(
        [
            {"t": 0.2, "preset": "transition", "gain_db": -18.0},
            {"t": 1.1, "preset": "hero_pop", "gain_db": -16.0},
            {"t": 2.0, "preset": "counter_tick", "gain_db": -22.0},
        ],
        sfx_dir=sfx_dir,
        out_path=tmp_path / "sfx.timeline.json",
        ensure_assets=True,
    )
    assert len(tl_payload["sounds"]) == 3

    target_dur = 3.0
    stems_dir = tmp_path / "stems_out"
    result = audio_master.export_dubbing_stems(
        voice_wav,
        stems_dir,
        timeline_path=tl_path,
        music_path=music_wav,
        duration=target_dur,
        base_dir=tmp_path,
    )

    manifest_path = stems_dir / "stems_manifest.json"
    assert result["manifest_path"] == manifest_path
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    # Spec metadata matches dist/localization_manifest.json contract
    spec = manifest["spec"]
    assert spec["codec"] == "pcm_s24le"
    assert spec["sample_rate_hz"] == 48000
    assert spec["bit_depth"] == 24
    assert spec["channels"] == 2
    assert spec["loudness_target_lufs"] == -14.0
    assert spec["true_peak_max_dbtp"] == -1.0
    assert spec["ducking_headroom_db"] == -16.0
    assert spec["sfx_gain_bounds_db"] == [-22.0, -15.0]
    assert manifest["target_duration_s"] == pytest.approx(target_dur, abs=1e-3)
    assert manifest["sfx_cue_count"] == 3
    assert manifest["has_music_bed"] is True

    # Real ffprobe verification + SHA-256 parity + non-silent signal for all 3 stems
    for stem_id, fname in (
        ("dialogue_ar_iq", "dialogue_ar_iq.wav"),
        ("sfx_bus_48khz", "sfx_bus_48khz.wav"),
        ("me_stem_48khz", "me_stem_48khz.wav"),
    ):
        wav_p = stems_dir / fname
        assert wav_p.is_file()
        info = audio_master.probe_audio_stream(wav_p)
        assert info["codec_name"] == "pcm_s24le"
        assert info["sample_rate"] == 48000
        assert info["channels"] == 2
        assert info["bit_depth"] == 24
        assert abs(float(info["duration"]) - target_dur) <= 0.05

        rec = manifest["stems"][stem_id]
        assert rec["filename"] == fname
        assert rec["sha256"] == _sha256_file(wav_p)
        assert rec["codec"] == "pcm_s24le"
        assert rec["sample_rate_hz"] == 48000
        assert rec["channels"] == 2
        assert rec["bit_depth"] == 24
        assert rec["size_bytes"] == wav_p.stat().st_size

        peak, rms = _measure_wav_peak_and_rms(wav_p)
        assert peak > 0.001, f"Expected non-silent audio in {fname}, got peak={peak}"
        assert rms > 0.0001, f"Expected non-silent RMS in {fname}, got rms={rms}"


def test_me_stem_contains_zero_narration_signal(tmp_path: Path):
    """When music_path=None and sounds=[], M&E and SFX stems must have zero narration bleed."""
    loud_voice = _write_sine_wav(
        tmp_path / "loud_voice.wav", freq_hz=1000.0, duration_s=1.5, amplitude=0.8
    )
    stems_dir = tmp_path / "stems_dry"
    audio_master.export_dubbing_stems(
        loud_voice,
        stems_dir,
        sounds=[],
        music_path=None,
        duration=1.5,
        base_dir=tmp_path,
    )

    dlg_peak, _ = _measure_wav_peak_and_rms(stems_dir / "dialogue_ar_iq.wav")
    sfx_peak, _ = _measure_wav_peak_and_rms(stems_dir / "sfx_bus_48khz.wav")
    me_peak, _ = _measure_wav_peak_and_rms(stems_dir / "me_stem_48khz.wav")

    assert dlg_peak > 0.05
    assert sfx_peak == 0.0
    assert me_peak == 0.0


def test_export_dubbing_stems_rejects_traversal_and_invalid_gains(tmp_path: Path):
    voice_wav = _write_sine_wav(tmp_path / "voice.wav", duration_s=1.0)
    sfx_wav = audio_master.synthesize_sfx_wav("transition", tmp_path / "sfx.wav")

    # Path traversal in out_dir, voice_path, music_path, timeline_path, and sound file
    with pytest.raises(ValueError, match="traversal"):
        audio_master.export_dubbing_stems(voice_wav, tmp_path / ".." / "escape")

    with pytest.raises(ValueError, match="traversal"):
        audio_master.export_dubbing_stems(tmp_path / ".." / "voice.wav", tmp_path / "out")

    with pytest.raises(ValueError, match="traversal"):
        audio_master.export_dubbing_stems(
            voice_wav, tmp_path / "out", music_path=tmp_path / ".." / "bed.wav"
        )

    with pytest.raises(ValueError, match="traversal"):
        audio_master.export_dubbing_stems(
            voice_wav,
            tmp_path / "out",
            sounds=[{"t": 0.1, "file": "../evil.wav", "gain_db": -18.0}],
        )

    # Containment escape when base_dir is set
    outside = tmp_path.parent / "outside_stems_test_dir"
    with pytest.raises(ValueError, match="outside allowed base directory"):
        audio_master.export_dubbing_stems(voice_wav, outside, base_dir=tmp_path)

    # Out-of-range gain values
    for bad_gain in (-65.0, 30.0, float("nan"), float("inf"), True):
        with pytest.raises(ValueError):
            audio_master.export_dubbing_stems(
                voice_wav, tmp_path / "out", music_db=bad_gain  # type: ignore[arg-type]
            )
        with pytest.raises(ValueError):
            audio_master.export_dubbing_stems(
                voice_wav,
                tmp_path / "out",
                sounds=[{"t": 0.1, "file": str(sfx_wav), "gain_db": bad_gain}],
            )


def test_finalize_master_export_stems_dir_backward_compat(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    # build_finalize_cmd remains 100% backward compatible when export_stems_dir is omitted or provided
    base_cmd = audio_master.build_finalize_cmd("in.mp4", "voice.wav", "out.mp4")
    with_stems_cmd = audio_master.build_finalize_cmd(
        "in.mp4", "voice.wav", "out.mp4", export_stems_dir=tmp_path / "stems"
    )
    assert base_cmd == with_stems_cmd

    with pytest.raises(ValueError, match="traversal"):
        audio_master.build_finalize_cmd("in.mp4", "voice.wav", "out.mp4", export_stems_dir="../escape")

    # finalize_master invokes export_dubbing_stems when export_stems_dir is supplied
    recorded_sub = []
    recorded_stems = []

    def fake_run(cmd, **kwargs):
        recorded_sub.append((cmd, kwargs))
        assert "timeout" in kwargs and kwargs["timeout"] > 0
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    def fake_export(voice_path, out_dir, **kwargs):
        recorded_stems.append((voice_path, out_dir, kwargs))
        return {"out_dir": Path(out_dir)}

    monkeypatch.setattr(audio_master.subprocess, "run", fake_run)
    monkeypatch.setattr(audio_master, "export_dubbing_stems", fake_export)

    out = audio_master.finalize_master(
        "in.mp4",
        "voice.wav",
        "out.mp4",
        timeline_path="sfx.json",
        music_path="bed.wav",
        export_stems_dir=tmp_path / "stems",
        timeout=120,
    )
    assert out == Path("out.mp4")
    assert len(recorded_sub) == 1
    assert len(recorded_stems) == 1
    assert recorded_stems[0][0] == "voice.wav"
    assert recorded_stems[0][1] == tmp_path / "stems"
    assert recorded_stems[0][2]["reference_media"] == "in.mp4"
    assert recorded_stems[0][2]["music_db"] == -16.0


# ---------------------------------------------------------------------------
# 2. Synthetic Clean `dist/` + `plan/` Fixture Builder for Live QC Tests
# ---------------------------------------------------------------------------

def _build_clean_deliver_tree(root: Path, *, include_valid_stem: bool = True) -> Path:
    """Create a complete, 100%-passing synthetic `videos/iraq-digital-govt/` + `plan/` tree under `root`."""
    deliver = root / "videos" / "iraq-digital-govt"
    thumbs_dir = deliver / "thumbnails"
    plan_dir = root / "plan"
    thumbs_dir.mkdir(parents=True, exist_ok=True)
    plan_dir.mkdir(parents=True, exist_ok=True)

    # 1. captions.ar.srt and captions.en.srt (exact 2-cue timing match, ends at 00:05:30,000 = 330s)
    ar_srt = (
        "1\n00:00:00,000 --> 00:02:10,000\n\u200fالمقدمة الرسمية للأرقام.\u200f\n\n"
        "2\n00:02:10,500 --> 00:05:30,000\n\u200fالخلاصة والاختبارات العملية.\u200f\n"
    )
    en_srt = (
        "1\n00:00:00,000 --> 00:02:10,000\nOfficial introduction to the figures.\n\n"
        "2\n00:02:10,500 --> 00:05:30,000\nSummary and practical tests.\n"
    )
    (deliver / "captions.ar.srt").write_text(ar_srt, encoding="utf-8")
    (deliver / "captions.en.srt").write_text(en_srt, encoding="utf-8")

    # 2. dist/thumbnails/manifest.json (portable POSIX paths, #12002B, no logo, >=2 variants, no 3rd badge)
    thumb_manifest = {
        "variant_id": "variant_a",
        "primary_variant": "variant_a",
        "output_path": "videos/iraq-digital-govt/thumbnails/ep01_4k.png",
        "bg_color": "#12002B",
        "has_channel_logo": False,
        "question_primary": "تخلصك من الورق؟",
        "question_secondary": "لو رسوم عالتوصيل؟",
        "rendered_boxes": {
            "question_primary": [1781, 910, 3456, 1104],
            "question_secondary": [1767, 1214, 3456, 1395],
        },
        "variants": {
            "variant_a": {
                "variant_id": "variant_a",
                "output_path": "videos/iraq-digital-govt/thumbnails/ep01_4k_a.png",
                "bg_color": "#12002B",
                "has_channel_logo": False,
                "question_primary": "تخلصك من الورق؟",
                "question_secondary": "لو رسوم عالتوصيل؟",
                "rendered_boxes": {
                    "question_primary": [1781, 910, 3456, 1104],
                    "question_secondary": [1767, 1214, 3456, 1395],
                },
            },
            "variant_b": {
                "variant_id": "variant_b",
                "output_path": "videos/iraq-digital-govt/thumbnails/ep01_4k_b.png",
                "bg_color": "#12002B",
                "has_channel_logo": False,
                "question_primary": "٩٤٪ كاش خارج المصارف؟",
                "question_secondary": "وين تروح الفلوس؟",
                "rendered_boxes": {
                    "question_primary": [1784, 949, 3456, 1114],
                    "question_secondary": [1795, 1224, 3456, 1361],
                },
            },
        },
    }
    (thumbs_dir / "manifest.json").write_text(
        json.dumps(thumb_manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 3. dist/metadata_seo.md (title <= 70 chars, ZERO token overlap with Variant A, monotonic chapters <= 330s)
    meta_md = (
        "# حزمة النشر\n\n"
        "## 1. عنوان يوتيوب\n\n"
        "`وزارة الحوكمة والاقتصاد الرقمي - حيث بدأت الكتابة، تبدأ الدولة الرقمية`\n\n"
        "## 2. مواصفات الصورة المصغّرة\n\n"
        "- الخلفية: `#12002B`\n\n"
        "## 3. وصف يوتيوب\n\n"
        "> نراجع بالأرقام والوثائق الرسمية واقع وزارة الاقتصاد الرقمي والحوكمة في العراق وتطبيق عراق باس ومؤشر البنك الدولي GTMI.\n\n"
        "### الفصول الزمنية (Chapters)\n"
        "- `00:00` المقدمة\n"
        "- `02:10` الحسابات\n"
        "- `05:15` الخاتمة\n"
    )
    (deliver / "metadata_seo.md").write_text(meta_md, encoding="utf-8")

    # 4. Copy valid live analytics_cadence.json & engagement_kit.md into synthetic episode dir
    (deliver / "analytics_cadence.json").write_text(
        (REPO_ROOT / "videos" / "iraq-digital-govt" / "analytics_cadence.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (deliver / "engagement_kit.md").write_text(
        (REPO_ROOT / "videos" / "iraq-digital-govt" / "engagement_kit.md").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    # 5. localization_manifest.json aligned to 2-cue synthetic SRTs
    loc_manifest = json.loads(
        (REPO_ROOT / "videos" / "iraq-digital-govt" / "localization_manifest.json").read_text(encoding="utf-8")
    )
    loc_manifest["captions_sync"]["ar_cue_count"] = 2
    loc_manifest["captions_sync"]["en_cue_count"] = 2
    loc_manifest["captions_sync"]["ok"] = True
    loc_manifest["captions_sync"]["exact_timing_match"] = True
    loc_manifest["captions_sync"]["errors"] = []
    (deliver / "localization_manifest.json").write_text(
        json.dumps(loc_manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 6. plan/sources_tool.py emitting clean deep HTTPS URLs with zero QA leaks
    sources_stub = (
        "#!/usr/bin/env python3\n"
        "import sys\n"
        "if len(sys.argv) >= 2 and sys.argv[1] == 'export-youtube':\n"
        "    print('- البنك الدولي: مؤشر نضج الحكومات الرقمية — https://www.worldbank.org/en/programs/govtech/gtmi')\n"
        "    print('- وكالة الأنباء العراقية: إعلان عراق باس — https://ina.iq/ar/economie/278346-.html')\n"
    )
    (plan_dir / "sources_tool.py").write_text(sources_stub, encoding="utf-8")

    # 7. Optional valid 48 kHz 24-bit stereo WAV stem under dist/stems/
    if include_valid_stem:
        _write_sine_wav(
            deliver / "stems" / "me_stem_48khz.wav",
            freq_hz=220.0,
            duration_s=0.5,
            sample_rate=48000,
            channels=2,
            sampwidth=3,  # 24-bit PCM -> pcm_s24le
            amplitude=0.15,
        )

    return root


# ---------------------------------------------------------------------------
# 3. `qc_local.check_live_delivery_readiness()` & `--audit-deliver` Tests
# ---------------------------------------------------------------------------

def test_live_delivery_readiness_passes_clean_synthetic_tree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    root = _build_clean_deliver_tree(tmp_path)
    audit = qc_local.check_live_delivery_readiness(root_dir=root)
    assert audit["ok"] is True, audit["violations"]
    assert audit["violations"] == []
    assert audit["checks"]["metadata_seo"]["ok"] is True
    assert audit["checks"]["thumbnails_manifest"]["ok"] is True
    assert audit["checks"]["sources_export"]["ok"] is True
    assert audit["checks"]["localization_and_kit"]["ok"] is True
    assert audit["checks"]["stems_wav"]["ok"] is True
    assert audit["checks"]["stems_wav"]["checked_count"] == 1

    # CLI --audit-deliver exits 0 and writes JSON when pointed at clean tree
    out_json = tmp_path / "audit_ok.json"
    monkeypatch.setattr(qc_local, "REPO_ROOT", root)
    qc_local.main(["--audit-deliver", "--score-json", str(out_json)])
    assert out_json.is_file()
    saved = json.loads(out_json.read_text(encoding="utf-8"))
    assert saved["ok"] is True


def test_live_delivery_readiness_catches_metadata_seo_and_chapter_failures(tmp_path: Path):
    # 1. Title > 70 chars
    r1 = _build_clean_deliver_tree(tmp_path / "case_long_title", include_valid_stem=False)
    meta_p = r1 / "videos" / "iraq-digital-govt" / "metadata_seo.md"
    long_title = "وزارة الاقتصاد الرقمي والحوكمة في العراق: مراجعة شاملة جداً للأرقام والوثائق والتشريعات"
    assert len(long_title) > 70
    meta_p.write_text(
        meta_p.read_text(encoding="utf-8").replace(
            "وزارة الحوكمة والاقتصاد الرقمي - حيث بدأت الكتابة، تبدأ الدولة الرقمية",
            long_title,
        ),
        encoding="utf-8",
    )
    a1 = qc_local.check_live_delivery_readiness(root_dir=r1)
    assert a1["ok"] is False
    assert any("primary title length" in v for v in a1["checks"]["metadata_seo"]["violations"])

    # 2. Title overlaps Variant A thumbnail question after diacritic stripping (تخلّصك vs تخلصك)
    r2 = _build_clean_deliver_tree(tmp_path / "case_overlap", include_valid_stem=False)
    meta_p2 = r2 / "videos" / "iraq-digital-govt" / "metadata_seo.md"
    meta_p2.write_text(
        meta_p2.read_text(encoding="utf-8").replace(
            "وزارة الحوكمة والاقتصاد الرقمي - حيث بدأت الكتابة، تبدأ الدولة الرقمية",
            "وزارة الاقتصاد الرقمي: تخلّصك فعلاً بالأرقام؟",
        ),
        encoding="utf-8",
    )
    a2 = qc_local.check_live_delivery_readiness(root_dir=r2)
    assert a2["ok"] is False
    assert any("overlaps Variant A" in v and "تخلصك" in v for v in a2["checks"]["metadata_seo"]["violations"])

    # 3. Chapter exceeds captions.ar.srt final cue end (330s)
    r3 = _build_clean_deliver_tree(tmp_path / "case_chapter_over", include_valid_stem=False)
    meta_p3 = r3 / "videos" / "iraq-digital-govt" / "metadata_seo.md"
    meta_p3.write_text(
        meta_p3.read_text(encoding="utf-8") + "- `09:00` فصل متجاوز لمدة الترجمة\n",
        encoding="utf-8",
    )
    a3 = qc_local.check_live_delivery_readiness(root_dir=r3)
    assert a3["ok"] is False
    assert any("exceed captions.ar.srt end" in v for v in a3["checks"]["metadata_seo"]["violations"])

    # 4. Non-monotonic chapters
    r4 = _build_clean_deliver_tree(tmp_path / "case_non_mono", include_valid_stem=False)
    meta_p4 = r4 / "videos" / "iraq-digital-govt" / "metadata_seo.md"
    meta_p4.write_text(
        meta_p4.read_text(encoding="utf-8").replace("`05:15`", "`01:00`"),
        encoding="utf-8",
    )
    a4 = qc_local.check_live_delivery_readiness(root_dir=r4)
    assert a4["ok"] is False
    assert any("not strictly monotonic" in v for v in a4["checks"]["metadata_seo"]["violations"])


def test_live_delivery_readiness_catches_thumbnail_manifest_failures(tmp_path: Path):
    # 1. /app/ container path + forbidden third badge text + wrong bg + logo=true
    root = _build_clean_deliver_tree(tmp_path / "case_thumb", include_valid_stem=False)
    tm_path = root / "videos" / "iraq-digital-govt" / "thumbnails" / "manifest.json"
    data = json.loads(tm_path.read_text(encoding="utf-8"))
    data["output_path"] = "/app/manim/dist/thumbnails/ep01_4k.png"
    data["highlight_badge"] = "بالأرقام الرسمية"
    data["rendered_boxes"]["badge"] = [100, 100, 300, 180]
    data["bg_color"] = "#000000"
    data["has_channel_logo"] = True
    del data["variants"]["variant_b"]
    tm_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    audit = qc_local.check_live_delivery_readiness(root_dir=root)
    assert audit["ok"] is False
    v_blob = "\n".join(audit["checks"]["thumbnails_manifest"]["violations"])
    assert "non-portable output_path" in v_blob
    assert "forbidden third badge text" in v_blob
    assert "rendered_boxes['badge']" in v_blob
    assert "#12002B" in v_blob
    assert "has_channel_logo must be false" in v_blob
    assert ">= 2 A/B variants" in v_blob


def test_live_delivery_readiness_catches_qa_leak_bare_url_kit_and_bad_stem(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    root = _build_clean_deliver_tree(tmp_path / "case_multi", include_valid_stem=False)

    # 1. QA leak + bare homepage URL in plan/sources_tool.py export-youtube
    (root / "plan" / "sources_tool.py").write_text(
        "#!/usr/bin/env python3\n"
        "import sys\n"
        "if len(sys.argv) >= 2 and sys.argv[1] == 'export-youtube':\n"
        "    print('- مصدر: فحص آلي SHA-256 — https://example.com/')\n",
        encoding="utf-8",
    )

    # 2. Missing satisfaction marker in engagement_kit.md
    eng_p = root / "videos" / "iraq-digital-govt" / "engagement_kit.md"
    eng_p.write_text(
        eng_p.read_text(encoding="utf-8").replace("Viewer Satisfaction Survey", "Removed Marker"),
        encoding="utf-8",
    )

    # 3. Invalid stem WAV (44.1 kHz, 16-bit, mono) in stems/
    _write_sine_wav(
        root / "videos" / "iraq-digital-govt" / "stems" / "bad_stem.wav",
        freq_hz=220.0,
        duration_s=0.4,
        sample_rate=44100,
        channels=1,
        sampwidth=2,  # pcm_s16le
    )

    audit = qc_local.check_live_delivery_readiness(root_dir=root)
    assert audit["ok"] is False
    assert any("leaked internal QA note" in v for v in audit["checks"]["sources_export"]["violations"])
    assert any("non-deep or non-HTTPS URL" in v for v in audit["checks"]["sources_export"]["violations"])
    assert any("Viewer Satisfaction Survey" in v for v in audit["checks"]["localization_and_kit"]["violations"])
    stem_v = "\n".join(audit["checks"]["stems_wav"]["violations"])
    assert "pcm_s24le" in stem_v
    assert "48000" in stem_v
    assert "channels=1" in stem_v

    # CLI --audit-deliver exits non-zero and writes JSON diagnostics
    out_json = tmp_path / "audit_fail.json"
    monkeypatch.setattr(qc_local, "REPO_ROOT", root)
    with pytest.raises(SystemExit) as exc_info:
        qc_local.main(["--audit-deliver", "--score-json", str(out_json)])
    assert exc_info.value.code == 1
    assert out_json.is_file()
    saved = json.loads(out_json.read_text(encoding="utf-8"))
    assert saved["ok"] is False
    assert len(saved["violations"]) >= 5


# ---------------------------------------------------------------------------
# 4. AST Subprocess Timeout & 5-Key Quality Gate Contract Verification
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("rel_path", ("pipeline/audio_master.py", "pipeline/qc_local.py"))
def test_wave6d_modified_modules_enforce_explicit_subprocess_timeouts(rel_path: str):
    file_path = REPO_ROOT / rel_path
    tree = ast.parse(file_path.read_text(encoding="utf-8"), filename=str(file_path))
    watched = {"run", "check_output", "check_call", "call"}
    found = 0
    missing = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "subprocess"
            and node.func.attr in watched
        ):
            found += 1
            kw_names = {kw.arg for kw in node.keywords if kw.arg is not None}
            if "timeout" not in kw_names:
                missing.append((node.lineno, ast.unparse(node)))
    assert found >= 1
    assert missing == [], f"{rel_path} has subprocess calls without timeout=: {missing}"


def test_qc_local_preserves_5_key_quality_weights():
    assert set(qc_local.QUALITY_WEIGHTS.keys()) == {
        "wcag_contrast",
        "retention_pacing",
        "root_pytest",
        "template_pytest",
        "core_and_smoke",
    }
    assert sum(qc_local.QUALITY_WEIGHTS.values()) == 100
    assert "tests/test_me_stems_and_live_qc.py" in qc_local.ALL_ROOT_TEST_SUITES
