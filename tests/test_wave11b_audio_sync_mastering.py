"""Wave 11B Regression & Integration Suite:
1. Chapter-bounded monotonic DP word-cue alignment (`components/cues.py`)
2. Automatic chapter `pad_to_audio_duration()` (`videos/iraq-digital-govt/chapters/anim_base.py`)
3. Local + global SFX timeline merge, QC telemetry preservation & auto-SFX stem synthesis (`pipeline/audio_master.py`)
4. Click-free ramped tension ducking, float32 peak limiting, WCAG 2.2 SC 1.4.7 (-20 dB),
   full-video outro duration in `finalize_master()`, and `audio_master.py --help` CLI.
"""
from __future__ import annotations

import json
import subprocess
import sys
import wave
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
EPISODE_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
for _p in (str(REPO_ROOT), str(EPISODE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from components import cues as cues_mod  # noqa: E402
from chapters import anim_base  # noqa: E402
from pipeline import audio_master  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _write_sine_wav(
    path: Path,
    *,
    freq_hz: float = 440.0,
    duration_s: float = 2.0,
    sample_rate: int = 48000,
    channels: int = 2,
    amplitude: float = 0.35,
) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = int(round(sample_rate * duration_s))
    t = np.arange(n, dtype=np.float64) / sample_rate
    mono = np.clip(np.rint(amplitude * np.sin(2.0 * np.pi * freq_hz * t) * 32767.0), -32767, 32767).astype("<i2")
    pcm = np.repeat(mono, channels) if channels > 1 else mono
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return path


def _decode_f32_left(wav_path: Path) -> np.ndarray:
    """Decode WAV to float32 and return left channel (no equal-power stereo downmix boost)."""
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
    arr = np.frombuffer(res.stdout, dtype="<f4")
    return arr[0::2] if arr.size >= 2 else arr


# ---------------------------------------------------------------------------
# 1. Chapter-Bounded Monotonic DP Word-Cue Alignment (`components/cues.py`)
# ---------------------------------------------------------------------------

def test_align_chapters_out_of_order_anchor_cannot_strand_later_chapters():
    """An anchor in ch01 whose word only appears in ch04 MUST NOT push the cursor
    into ch04 and strand ch02/ch03/ch04 cues at the end of the timeline."""
    words = [
        # ch01 (~0..10s)
        {"word": "معاملتك", "start": 0.5, "end": 1.0},
        {"word": "الوزارة", "start": 4.0, "end": 4.6},
        {"word": "القانون", "start": 8.0, "end": 8.5},
        # ch02 (~12..22s)
        {"word": "السحابة", "start": 12.5, "end": 13.0},
        {"word": "البيانات", "start": 16.5, "end": 17.0},
        {"word": "الرسوم", "start": 20.5, "end": 21.0},
        # ch03 (~24..34s)
        {"word": "الموازنة", "start": 24.5, "end": 25.0},
        {"word": "النفط", "start": 28.5, "end": 29.0},
        {"word": "البرلمان", "start": 32.5, "end": 33.0},
        # ch04 (~36..46s) — contains the late-occurring word "الخلاصة"
        {"word": "الاختبارات", "start": 36.5, "end": 37.0},
        {"word": "الخلاصة", "start": 42.0, "end": 42.8},
        {"word": "المستقبل", "start": 45.0, "end": 45.8},
    ]
    chapters = {
        "ch01": [
            ("c1.start", "معاملتك", 0.0),
            # Out-of-order / missing-in-ch01 anchor that only appears in ch04 at 42.0s!
            ("c1.outlier", "الخلاصة", 2.0),
            ("c1.ministry", "الوزارة", 4.0),
            ("c1.law", "القانون", 8.0),
        ],
        "ch02": [
            ("c2.cloud", "السحابة", 0.0),
            ("c2.data", "البيانات", 4.0),
            ("c2.fees", "الرسوم", 8.0),
        ],
        "ch03": [
            ("c3.budget", "الموازنة", 0.0),
            ("c3.oil", "النفط", 4.0),
            ("c3.parl", "البرلمان", 8.0),
        ],
        "ch04": [
            ("c4.tests", "الاختبارات", 0.0),
            ("c4.summary", "الخلاصة", 5.0),
            ("c4.future", "المستقبل", 8.0),
        ],
    }

    aligned = cues_mod.align_chapters_word_cues(chapters, words)

    # ch01 outlier must NOT match 42.0s; instead it interpolates between 0.5s and 4.0s
    assert aligned["ch01"]["c1.start"]["start"] == pytest.approx(0.5)
    assert aligned["ch01"]["c1.outlier"]["matched"] is False
    assert 0.5 <= aligned["ch01"]["c1.outlier"]["start"] <= 4.0
    assert aligned["ch01"]["c1.ministry"]["start"] == pytest.approx(4.0)
    assert aligned["ch01"]["c1.law"]["start"] == pytest.approx(8.0)

    # Subsequent chapters MUST remain 100% matched and strictly monotonic
    assert aligned["ch02"]["c2.cloud"]["start"] == pytest.approx(12.5)
    assert aligned["ch02"]["c2.data"]["start"] == pytest.approx(16.5)
    assert aligned["ch02"]["c2.fees"]["start"] == pytest.approx(20.5)
    assert aligned["ch03"]["c3.budget"]["start"] == pytest.approx(24.5)
    assert aligned["ch03"]["c3.oil"]["start"] == pytest.approx(28.5)
    assert aligned["ch03"]["c3.parl"]["start"] == pytest.approx(32.5)
    assert aligned["ch04"]["c4.tests"]["start"] == pytest.approx(36.5)
    assert aligned["ch04"]["c4.summary"]["start"] == pytest.approx(42.0)
    assert aligned["ch04"]["c4.future"]["start"] == pytest.approx(45.0)


def test_align_word_cues_dp_skips_intra_chapter_outlier_and_interpolates():
    """Within a single chapter, DP skips a single out-of-order anchor rather than
    stranding all remaining cues in the chapter."""
    words = [
        {"word": "أولا", "start": 1.0, "end": 1.4},
        {"word": "ثانيا", "start": 3.0, "end": 3.4},
        {"word": "ثالثا", "start": 5.0, "end": 5.4},
        {"word": "رابعا", "start": 7.0, "end": 7.4},
        {"word": "خامسا", "start": 9.0, "end": 9.4},
    ]
    cues = [
        ("k1", "أولا", 1.0),
        ("k_bad", "خامسا", 2.0),  # appears at the very end (9.0s)
        ("k2", "ثانيا", 3.0),
        ("k3", "ثالثا", 5.0),
        ("k4", "رابعا", 7.0),
    ]
    aligned = cues_mod.align_word_cues_to_words(cues, words)
    assert aligned["k1"]["start"] == pytest.approx(1.0)
    assert aligned["k_bad"]["matched"] is False
    assert 1.0 <= aligned["k_bad"]["start"] <= 3.0
    assert aligned["k2"]["start"] == pytest.approx(3.0)
    assert aligned["k3"]["start"] == pytest.approx(5.0)
    assert aligned["k4"]["start"] == pytest.approx(7.0)

    # Empty ASR word list falls back cleanly without error
    empty_aligned = cues_mod.align_chapters_word_cues({"ch01": cues}, [])
    assert all(not v["matched"] for v in empty_aligned["ch01"].values())


# ---------------------------------------------------------------------------
# 2. Automatic Chapter `pad_to_audio_duration()` (`anim_base.py`)
# ---------------------------------------------------------------------------

def test_chapter_driver_construct_pads_to_audio_duration_eliminating_cumulative_drift(
    monkeypatch: pytest.MonkeyPatch,
):
    """Both overriding subclasses (like Chapter01..14) and default ChapterDriver subclasses
    automatically call `pad_to_audio_duration()` at chapter end when `audio_duration` is set,
    eliminating the -5.85s (13 * 0.45s) cumulative crossfade drift."""
    class CustomChapter(anim_base.ChapterDriver):
        chapter_id = "ch01"
        word_cues = [("s01.a", "test", 0.0)]
        SHOTS = ()

        def cue_chapter_sfx(self):
            pass

        def construct(self):
            self.run_standard_chapter()
            self.wait(10.0)

    # 1) When audio_duration is None -> pad_to_audio_duration is NOT invoked
    sc_none = CustomChapter()
    sc_none.audio_duration = None
    pad_calls: list[float] = []
    monkeypatch.setattr(sc_none, "init_cues", lambda **kw: None)
    monkeypatch.setattr(sc_none, "run_chapter_shots", lambda shots: None)
    monkeypatch.setattr(sc_none, "wait", lambda d=1.0, **kw: None)
    monkeypatch.setattr(sc_none, "pad_to_audio_duration", lambda: pad_calls.append(1.0) or 0.0)
    sc_none.construct()
    assert pad_calls == []

    # 2) Simulate 14 chapters with audio_duration=30.0s and xfade=0.45s:
    #    shots finish 0.45s early (at 30.0s); pad_to_audio_duration pads chapters 1..13 to 30.45s
    xfade = cues_mod.DEFAULT_CHAPTER_XFADE_SEC
    rendered_durations: list[float] = []
    for idx in range(14):
        sc = CustomChapter()
        sc.audio_duration = 30.0
        sc.is_last_chapter = idx == 13
        sc.xfade_dur = xfade
        clock = {"t": 0.0}
        monkeypatch.setattr(type(sc), "time", property(lambda _self, c=clock: c["t"]))
        monkeypatch.setattr(sc, "init_cues", lambda **kw: None)
        monkeypatch.setattr(sc, "run_chapter_shots", lambda shots: None)

        def _fake_wait(dur=1.0, _c=clock, **_kw):
            _c["t"] += float(dur)

        monkeypatch.setattr(sc, "wait", _fake_wait)
        sc.construct()
        rendered_durations.append(clock["t"])

    # Concatenated total with 13 crossfades of 0.45s equals exact 14 * 30.0 = 420.0s (0.0s drift!)
    concat_total = sum(rendered_durations) - 13 * xfade
    assert concat_total == pytest.approx(14 * 30.0, abs=0.05)


# ---------------------------------------------------------------------------
# 3. SFX Timeline Merge (Local + Global) & QC Telemetry Preservation
# ---------------------------------------------------------------------------

def test_merge_chapter_sfx_timelines_handles_global_timestamps_and_preserves_qc(tmp_path: Path):
    sfx_dir = tmp_path / "sfx"
    ch1_tl = tmp_path / "sfx-ch01.timeline.json"
    ch2_tl = tmp_path / "sfx-ch02.timeline.json"
    ch3_tl = tmp_path / "sfx-ch03.timeline.json"

    # Durations: 50.0, 40.0, 30.0 with xfade=0.45 -> offsets: 0.0, 49.55, 89.10, total=119.10
    ch1_tl.write_text(json.dumps({
        "sounds": [{"t": 3.0, "preset": "hero_pop"}],
        "layout_issues": [{"kind": "text_overlap", "detail": "ch01 overlap"}],
        "late_cues": [{"cue": "s01.loop", "drift_s": 0.12}],
    }), encoding="utf-8")
    # Chapter 2 uses GLOBAL `self.now` timestamps (55.0s and 82.0s > ch2 duration 40.0s!)
    ch2_tl.write_text(json.dumps({
        "sounds": [
            {"t": 55.0, "preset": "alert"},
            {"t": 82.0, "preset": "stinger"},
        ],
        "layout_issues": [{"kind": "outside_smpte_safe", "detail": "ch02 margin"}],
        "late_cues": [],
    }), encoding="utf-8")
    # Chapter 3 uses chapter-local timestamps
    ch3_tl.write_text(json.dumps({
        "sounds": [{"t": 2.5, "preset": "payoff_stinger"}],
        "layout_issues": [],
        "late_cues": [{"cue": "s10.out", "drift_s": 0.08}],
    }), encoding="utf-8")

    merged, out_path = audio_master.merge_chapter_sfx_timelines(
        [
            {"chapter_id": "ch01", "duration": 50.0, "timeline_path": ch1_tl},
            {"chapter_id": "ch02", "duration": 40.0, "timeline_path": ch2_tl},
            {"chapter_id": "ch03", "duration": 30.0, "timeline_path": ch3_tl},
        ],
        xfade_dur=0.45,
        sfx_dir=sfx_dir,
        out_path=tmp_path / "master.timeline.json",
    )
    assert out_path.is_file()
    by_ch = {}
    for ev in merged["sounds"]:
        by_ch.setdefault(ev["chapter"], []).append(ev)

    assert by_ch["ch01"][0]["t"] == pytest.approx(3.0)
    assert [e["t"] for e in by_ch["ch02"]] == pytest.approx([55.0, 82.0])
    assert [e["local_t"] for e in by_ch["ch02"]] == pytest.approx([5.45, 32.45], abs=1e-3)
    assert by_ch["ch03"][0]["t"] == pytest.approx(91.6, abs=1e-3)

    # QC telemetry preserved with chapter tags
    assert len(merged["layout_issues"]) == 2
    assert {i["chapter"] for i in merged["layout_issues"]} == {"ch01", "ch02"}
    assert len(merged["late_cues"]) == 2
    assert {c["chapter"] for c in merged["late_cues"]} == {"ch01", "ch03"}

    # Genuinely out-of-range timestamps still raise ValueError
    with pytest.raises(ValueError, match="exceeds chapter duration"):
        audio_master.merge_chapter_sfx_timelines(
            [{"chapter_id": "ch01", "duration": 10.0, "sounds": [{"t": 99.0, "preset": "alert"}]}],
            sfx_dir=sfx_dir,
            out_path=tmp_path / "bad.json",
        )


def test_export_dubbing_stems_auto_synthesizes_missing_procedural_sfx(tmp_path: Path):
    voice_wav = _write_sine_wav(tmp_path / "voice.wav", freq_hz=300.0, duration_s=1.5, amplitude=0.25)
    missing_sfx = tmp_path / "missing_sfx" / "pop_subtle.wav"
    assert not missing_sfx.exists()

    stems_dir = tmp_path / "stems"
    res = audio_master.export_dubbing_stems(
        voice_wav,
        stems_dir,
        sounds=[
            {"t": 0.25, "file": str(missing_sfx), "preset": "hero_pop", "gain_db": -20.0},
            {"t": 0.80, "preset": "stinger", "gain_db": -20.0},
        ],
        duration=1.5,
        base_dir=tmp_path,
    )
    assert missing_sfx.is_file() and missing_sfx.stat().st_size > 44
    assert res["manifest"]["sfx_cue_count"] == 2
    assert (stems_dir / "sfx_bus_48khz.wav").is_file()


# ---------------------------------------------------------------------------
# 4. Click-Free Ducking, Float32 Limiting, WCAG SC 1.4.7, Outro & CLI
# ---------------------------------------------------------------------------

def test_click_free_ramped_tension_ducking_and_wcag_20db_headroom(tmp_path: Path):
    assert audio_master.WCAG_BG_HEADROOM_DB == -20.0
    for preset_name, cfg in audio_master.SFX_PRESETS.items():
        assert cfg["gain_db"] <= -20.0, f"Preset {preset_name} exceeds WCAG -20 dB ceiling: {cfg}"

    filt = audio_master.build_tension_ducking_filter(
        [
            {"t": 0.5, "preset": "riser"},
            {"t": 2.2, "preset": "payoff_stinger"},
        ],
        base_db=-20.0,
        attack_s=0.05,
        release_s=0.08,
    )
    # Ramped envelopes use min(...) linear attack/release instead of instantaneous constant steps;
    # riser dip [1.500, 1.950] and payoff_stinger dip [2.200, 2.650] coalesce cleanly within coalesce_gap_s=0.35.
    assert "min(1,min(" in filt
    assert "between(t,0.500,1.500)" in filt
    assert "between(t,1.500,2.650)" in filt

    # With a wider separation (> coalesce_gap_s), payoff_stinger emits its own ramped dip window
    filt_sep = audio_master.build_tension_ducking_filter(
        [
            {"t": 0.5, "preset": "riser"},
            {"t": 2.5, "preset": "payoff_stinger"},
        ],
        base_db=-20.0,
        attack_s=0.05,
        release_s=0.08,
    )
    assert "between(t,2.500," in filt_sep

    # Real FFmpeg render of a steady 220 Hz music bed through the tension filter -> zero click spikes
    bed = _write_sine_wav(tmp_path / "bed.wav", freq_hz=220.0, duration_s=3.0, amplitude=0.5)
    ducked = tmp_path / "ducked.wav"
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-v", "error", "-y",
            "-i", str(bed),
            "-af", f"{audio_master.MIX_FORMAT_FILTER},{filt}",
            "-c:a", "pcm_f32le", "-ar", "48000", str(ducked),
        ],
        check=True,
        capture_output=True,
        timeout=30,
    )
    samples = _decode_f32_left(ducked)
    assert samples.size > 48000 * 2
    # Maximum sample-to-sample jump on a 220 Hz sine at 48 kHz (amp ~0.05) should be tiny (< 0.02)
    max_step = float(np.max(np.abs(np.diff(samples))))
    assert max_step < 0.02, f"Detected click discontinuity in tension-ducked bed: max_step={max_step:.4f}"

    # build_dynamic_ducked_mix_cmd enforces WCAG -20.0 dB ceiling even if caller passes hotter levels
    voice = _write_sine_wav(tmp_path / "v.wav", freq_hz=350.0, duration_s=1.0, amplitude=0.4)
    sfx = audio_master.synthesize_sfx_wav("alert", tmp_path / "alert.wav")
    cmd = audio_master.build_dynamic_ducked_mix_cmd(
        voice,
        tmp_path / "mix.wav",
        duration=1.0,
        music_path=bed,
        sounds=[{"t": 0.2, "file": str(sfx), "gain_db": -12.0}],
        music_db=-14.0,
        base_dir=tmp_path,
    )
    joined = " ".join(cmd)
    assert "volume=-20.00dB" in joined
    assert "sample_fmts=fltp" in joined
    assert "alimiter=limit=0.8913" in joined


def test_float32_mixing_peak_limiter_prevents_clipping(tmp_path: Path):
    """Overlapping hot stems mixed in float32 are peak-limited below 0 dBFS before PCM export."""
    hot_a = _write_sine_wav(tmp_path / "hot_a.wav", freq_hz=300.0, duration_s=1.0, amplitude=0.95)
    hot_b = _write_sine_wav(tmp_path / "hot_b.wav", freq_hz=300.0, duration_s=1.0, amplitude=0.95)
    out_sfx = tmp_path / "limited_sfx.wav"

    audio_master._render_sfx_bus_stem(
        [
            {"t": 0.0, "file": hot_a, "gain_db": 0.0},
            {"t": 0.0, "file": hot_b, "gain_db": 0.0},
        ],
        out_sfx,
        duration=1.0,
        timeout=30,
    )
    samples = _decode_f32_left(out_sfx)
    peak = float(np.max(np.abs(samples)))
    assert 0.5 < peak <= 0.93, f"Expected peak-limited output <= 0.93 (-1 dBFS), got {peak:.4f}"


def test_finalize_master_extends_music_and_outro_stinger_to_full_video_duration(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """When video duration (3.5s) exceeds voiceover duration (1.5s), finalize_master()
    extends the music bed and outro stinger to the full 3.5s video duration."""
    voice = _write_sine_wav(tmp_path / "voice_short.wav", freq_hz=320.0, duration_s=1.5, amplitude=0.35)
    music = _write_sine_wav(tmp_path / "music.wav", freq_hz=180.0, duration_s=2.0, amplitude=0.4)
    stinger = audio_master.synthesize_sfx_wav("payoff_stinger", tmp_path / "payoff_stinger.wav")

    # Create a real 3.5s silent test video via FFmpeg
    video = tmp_path / "video_3p5s.mp4"
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=0x12002B:s=320x180:r=30:d=3.5",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video),
        ],
        check=True,
        capture_output=True,
        timeout=30,
    )

    tl_path = tmp_path / "sfx.timeline.json"
    tl_path.write_text(json.dumps({
        "sounds": [{"t": 2.6, "file": str(stinger), "gain_db": -20.0, "preset": "payoff_stinger"}]
    }), encoding="utf-8")

    orig_run = audio_master.subprocess.run
    captured: dict[str, object] = {}

    def intercept_run(cmd, **kwargs):
        # Let the real FFmpeg tension-ducked mix execute, but inspect its output before finalize.py
        if any("finalize.py" in str(arg) for arg in cmd):
            v_idx = cmd.index("--voice")
            mixed_wav = Path(cmd[v_idx + 1])
            info = audio_master.probe_audio_stream(mixed_wav)
            samples = _decode_f32_left(mixed_wav)
            captured["duration"] = info["duration"]
            # Outro region [2.0s..3.4s] after voiceover ended at 1.5s must be non-silent!
            outro_slice = samples[int(2.0 * 48000): int(3.4 * 48000)]
            captured["outro_peak"] = float(np.max(np.abs(outro_slice))) if outro_slice.size else 0.0
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        return orig_run(cmd, **kwargs)

    monkeypatch.setattr(audio_master.subprocess, "run", intercept_run)

    out_mp4 = tmp_path / "master.mp4"
    audio_master.finalize_master(
        video,
        voice,
        out_mp4,
        timeline_path=tl_path,
        music_path=music,
        music_db=-22.0,
        timeout=60,
    )

    assert captured["duration"] == pytest.approx(3.5, abs=0.1)
    assert captured["outro_peak"] > 0.005, f"Outro audio was truncated: {captured}"


def test_audio_master_cli_help_prints_usage_and_exits_zero():
    res = subprocess.run(
        [sys.executable, str(REPO_ROOT / "pipeline" / "audio_master.py"), "--help"],
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert res.returncode == 0, f"CLI --help failed: {res.stderr}"
    assert "usage:" in res.stdout.lower()
    for subcmd in ("synthesize-sfx", "merge-sfx", "export-stems", "measure-loudness", "finalize"):
        assert subcmd in res.stdout
