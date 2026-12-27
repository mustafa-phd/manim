"""Wave 16D Regression & Integration Suite:
1. Standalone YouTube Studio Multi-Language Audio (MLA) CLI (`--export-mla` / `--dub-lang`)
   with two-pass `-14.0 LUFS` / `-1.0 dBTP` loudness normalization and `AAC-LC 48 kHz` output.
2. Localized English chapter timestamps (`chapters_en`, `chapters_en_text`) & Arabic WebVTT
   track entries (`ar_vtt`, `ar_vtt_headers`) in `dist/localization_manifest.json`.
3. Makefile `validate-captions` covering both Arabic and English SRT/VTT captions.
4. Decoupling of `iraq-digital-govt` episode data into `videos/iraq-digital-govt/episode_config.py`
   loaded dynamically by `--episode` slug.
5. Removal of verified zero-caller dead code (`mux_mla_tracks`, `LEGACY_DUBBING_STEMS_DIR`,
   `CANONICAL_EN_CUES`) and stale 9:16 Shorts docstrings while preserving opt-in future profiles.
6. Approved Iraqi Arabic brand terminology (`كوكل`, zero forbidden `\u063a\u0648\u063a\u0644`).
"""
from __future__ import annotations

import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import audio_master  # noqa: E402
from pipeline import localization_and_publish as lp  # noqa: E402


def _write_sine_wav(
    path: Path,
    *,
    freq_hz: float = 330.0,
    duration_s: float = 2.5,
    sample_rate: int = 48000,
    channels: int = 2,
    amplitude: float = 0.25,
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


# ---------------------------------------------------------------------------
# 1. Standalone YouTube Studio Multi-Language Audio (MLA) CLI & Two-Pass Export
# ---------------------------------------------------------------------------


def test_mla_standalone_export_cmd_uses_two_pass_loudnorm_and_aac_lc_48khz(tmp_path: Path):
    dub = _write_sine_wav(tmp_path / "dub_en.wav", freq_hz=320.0, duration_s=1.0)
    me = _write_sine_wav(tmp_path / "me_stem.wav", freq_hz=180.0, duration_s=1.0, amplitude=0.1)
    out_m4a = tmp_path / "mla_en.m4a"

    p1_cmd = audio_master.build_mla_standalone_export_cmd(
        dub, out_m4a, dub_lang="en", me_stem_path=me, pass1_only=True
    )
    p1_str = " ".join(p1_cmd)
    assert "loudnorm=I=-14.0:TP=-1.0:LRA=11:print_format=json" in p1_str
    assert "-f null -" in p1_str

    measured = {
        "input_i": "-18.2",
        "input_tp": "-3.5",
        "input_lra": "4.0",
        "input_thresh": "-28.4",
        "target_offset": "0.15",
    }
    p2_cmd = audio_master.build_mla_standalone_export_cmd(
        dub, out_m4a, dub_lang="en", me_stem_path=me, measured_loudnorm=measured, pass1_only=False
    )
    p2_str = " ".join(p2_cmd)
    assert "measured_I=-18.2" in p2_str
    assert "linear=true" in p2_str
    assert "-c:a aac" in p2_str
    assert "-profile:a aac_low" in p2_str
    assert "-ar 48000" in p2_str
    assert "-ac 2" in p2_str
    assert "language=eng" in p2_str

    with pytest.raises(ValueError, match="Invalid --dub-lang"):
        audio_master.build_mla_standalone_export_cmd(dub, out_m4a, dub_lang="bad lang!")


def test_mla_standalone_real_ffmpeg_two_pass_export_and_cli(tmp_path: Path):
    dub = _write_sine_wav(tmp_path / "dub_en.wav", freq_hz=440.0, duration_s=2.5, amplitude=0.22)
    me = _write_sine_wav(tmp_path / "me_stem.wav", freq_hz=220.0, duration_s=2.5, amplitude=0.05)
    out_m4a = tmp_path / "mla_audio_en.m4a"

    # Run via CLI --export-mla --dub-lang en
    proc = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "pipeline" / "audio_master.py"),
            "--export-mla",
            "--dub-lang",
            "en",
            "--voice",
            str(dub),
            "--me-stem",
            str(me),
            "--out",
            str(out_m4a),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert proc.returncode == 0, f"MLA CLI failed: {proc.stderr}"
    payload = json.loads(proc.stdout)
    assert payload["dub_lang"] == "en"
    assert payload["iso_639_2"] == "eng"
    assert payload["codec"] == "aac"
    assert payload["audio_profile"] == "aac_low"
    assert payload["sample_rate"] == 48000
    assert payload["channels"] == 2
    assert payload["target_lufs"] == -14.0
    assert payload["true_peak_dbtp"] == -1.0
    assert payload["two_pass_loudnorm"] is True
    assert payload["used_me_stem"] is True
    assert out_m4a.is_file() and out_m4a.stat().st_size > 1024

    # Verify real AAC-LC 48 kHz stereo stream and language metadata via ffprobe
    probe = subprocess.run(
        [
            "ffprobe", "-v", "error", "-print_format", "json",
            "-show_streams", str(out_m4a),
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    streams = json.loads(probe.stdout)["streams"]
    assert len(streams) == 1
    st = streams[0]
    assert st["codec_name"] == "aac"
    assert st["profile"].lower() == "lc"
    assert int(st["sample_rate"]) == 48000
    assert int(st["channels"]) == 2
    assert (st.get("tags") or {}).get("language") == "eng"

    # Also verify `export-mla` subcommand works without M&E stem
    out_fr = tmp_path / "mla_audio_fr.m4a"
    proc_sub = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "pipeline" / "audio_master.py"),
            "export-mla",
            "--dub-lang",
            "fr",
            "--voice",
            str(dub),
            "--out",
            str(out_fr),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert proc_sub.returncode == 0, f"export-mla subcommand failed: {proc_sub.stderr}"
    sub_payload = json.loads(proc_sub.stdout)
    assert sub_payload["iso_639_2"] == "fra"
    assert sub_payload["two_pass_loudnorm"] is True
    assert out_fr.is_file()


# ---------------------------------------------------------------------------
# 2. English Chapters & Arabic VTT Track Entries in localization_manifest.json
# ---------------------------------------------------------------------------


def test_localization_manifest_contains_en_chapters_ar_vtt_and_mla_spec():
    manifest_path = REPO_ROOT / "videos" / "iraq-digital-govt" / "localization_manifest.json"
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    # Arabic VTT track entries
    tracks = manifest["caption_tracks"]
    assert tracks["ar_srt"] == "videos/iraq-digital-govt/captions.ar.srt"
    assert tracks["ar_vtt"] == "videos/iraq-digital-govt/captions.ar.vtt"
    assert tracks["ar_vtt_headers"] == ["WEBVTT", "Kind: captions", "Language: ar"]
    assert tracks["en_srt"] == "videos/iraq-digital-govt/captions.en.srt"
    assert tracks["en_vtt"] == "videos/iraq-digital-govt/captions.en.vtt"
    assert tracks["en_vtt_headers"] == ["WEBVTT", "Kind: captions", "Language: en"]
    assert tracks["cue_count"] == 403

    # Localized English chapters (14 concise 1-4 word titles matching canonical chapters)
    chapters = manifest["chapters"]
    chapters_en = manifest["chapters_en"]
    assert len(chapters) == 14
    assert len(chapters_en) == 14
    for ch, ch_en in zip(chapters, chapters_en):
        assert ch_en["index"] == ch["index"]
        assert ch_en["timestamp"] == ch["timestamp"]
        assert ch_en["start_seconds"] == ch["start_seconds"]
        assert ch_en["title"] == ch["title_en"]
        words = ch_en["title"].split()
        assert 1 <= len(words) <= 4, f"Chapter EN title must be 1-4 words: {ch_en['title']!r}"

    # YouTube-Studio-pasteable English chapter text block
    en_lines = manifest["chapters_en_text"].splitlines()
    assert len(en_lines) == 14
    assert en_lines[0] == "00:00 Intro"
    assert en_lines[-1] == "27:07 Outro"

    # Standalone MLA audio spec present
    mla = manifest["mla_audio_spec"]
    assert mla["codec"] == "aac"
    assert mla["audio_profile"] == "aac_low"
    assert mla["sample_rate_hz"] == 48000
    assert mla["loudness_target_lufs"] == -14.0
    assert mla["true_peak_max_dbtp"] == -1.0
    assert mla["two_pass_loudnorm"] is True


# ---------------------------------------------------------------------------
# 3. Makefile Validates Both Arabic & English SRT/VTT Captions
# ---------------------------------------------------------------------------


def test_makefile_validate_captions_covers_ar_and_en_srt_vtt():
    mk = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    assert "videos/iraq-digital-govt/captions.ar.srt" in mk
    assert "videos/iraq-digital-govt/captions.ar.vtt" in mk
    assert "videos/iraq-digital-govt/captions.en.srt --max-cpl 42 --max-cps 20 --no-rtl-marks" in mk
    assert "videos/iraq-digital-govt/captions.en.vtt --max-cpl 42 --max-cps 20 --no-rtl-marks" in mk


# ---------------------------------------------------------------------------
# 4. Episode Data Decoupling (`videos/iraq-digital-govt/episode_config.py`)
# ---------------------------------------------------------------------------


def test_episode_config_decoupled_and_loaded_dynamically():
    ep_cfg_path = REPO_ROOT / "videos" / "iraq-digital-govt" / "episode_config.py"
    assert ep_cfg_path.is_file()

    cfg = lp.load_episode_config("iraq-digital-govt")
    assert cfg.EPISODE_SLUG == "iraq-digital-govt"
    assert len(cfg.CHAPTER_TITLES_EN) == 14
    assert len(cfg.CANONICAL_EN_BY_AR_KEY_PAIRS) == 398
    assert lp.resolve_episode_script_path("iraq-digital-govt").name == "script-round36.txt"
    assert audio_master.resolve_episode_script_path("iraq-digital-govt").name == "script-round36.txt"

    # Rejects path traversal and missing episodes
    with pytest.raises(ValueError, match="Invalid episode slug"):
        lp.load_episode_config("../etc")
    with pytest.raises(FileNotFoundError):
        lp.load_episode_config("nonexistent-episode-xyz")

    # Shared pipeline/localization_and_publish.py no longer hardcodes episode translation table
    lp_src = (REPO_ROOT / "pipeline" / "localization_and_publish.py").read_text(encoding="utf-8")
    assert "Your paperwork & wallet are on the line." not in lp_src
    assert "iraq-digital-economy-ministry-2026" not in lp_src
    assert "--episode" in lp_src


# ---------------------------------------------------------------------------
# 5. Dead Code & Stale 9:16 Shorts Cleanup + Approved Arabic Terminology
# ---------------------------------------------------------------------------


def test_dead_code_and_stale_shorts_docstrings_removed_and_terminology_enforced():
    # Verified dead symbols removed
    assert not hasattr(audio_master, "LEGACY_DUBBING_STEMS_DIR")
    assert not hasattr(audio_master, "mux_mla_tracks")
    assert not hasattr(lp, "CANONICAL_EN_CUES")
    assert not hasattr(lp, "DELIVER_DIR")

    # Future-only opt-in vertical profile preserved for existing export profile tests
    assert "vertical-1080p30" in audio_master.OPTIONAL_VERTICAL_PROFILES
    assert audio_master.FUTURE_VERTICAL_9X16_REFERENCE_SPEC["enabled_for_current_episode"] is False

    # Stale 9:16 Shorts packaging docstrings removed from pipeline/audio_master.py
    am_src = (REPO_ROOT / "pipeline" / "audio_master.py").read_text(encoding="utf-8")
    assert "Native 9:16 Vertical Shorts Packaging" not in am_src
    assert "9:16 vertical Shorts/Reels (<=28 CPL)" not in am_src

    # Approved Arabic terminology: always كوكل, zero forbidden \u063a\u0648\u063a\u0644
    forbidden = "\u063a\u0648\u063a\u0644"
    for rel in (
        "pipeline/audio_master.py",
        "pipeline/localization_and_publish.py",
        "videos/iraq-digital-govt/episode_config.py",
        "videos/iraq-digital-govt/localization_manifest.json",
    ):
        txt = (REPO_ROOT / rel).read_text(encoding="utf-8")
        assert forbidden not in txt, f"Forbidden Arabic Google spelling found in {rel}"
