"""Comprehensive Wave 6E test suite for canonical episode facts, scene-bound Shorts captions,
3D Manim hero thumbnails, portable manifest paths, delivery packaging, and subprocess timeouts.
"""
from __future__ import annotations

import ast
import dataclasses
import importlib.util
import json
from pathlib import Path

import pytest
from PIL import Image

from pipeline import build_video
from pipeline import episode_facts
from pipeline import thumbnail_gen
from shorts.captions import strip_bidi_controls, validate_webvtt
from shorts.scene import (
    DEFAULT_RETENTION_BEATS,
    SHORTS_CATALOG,
    IraqTrillionShortScene,
    find_banned_disclaimers,
)
from pipeline.thumbnail_gen import (
    DARK_INDIGO,
    DEFAULT_MANIFEST_JSON,
    HERO_RENDER_MODE,
    HERO_THREE_D_COMPONENTS,
    THUMB_HEIGHT,
    THUMB_WIDTH,
    ThumbnailSpec,
    _prepare_pil_kufi_render_text,
    build_default_ab_specs,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
SHORT_SRT = REPO_ROOT / "deliver" / "captions_short.ar.srt"
SHORT_VTT = REPO_ROOT / "deliver" / "captions_short.ar.vtt"
METADATA_MD = REPO_ROOT / "deliver" / "metadata_seo.md"


def _load_template_captions():
    cap_path = REPO_ROOT / "template" / "scripts" / "captions.py"
    spec = importlib.util.spec_from_file_location("_wave6e_template_captions", cap_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_package_delivery():
    pkg_path = REPO_ROOT / "template" / "scripts" / "package_delivery.py"
    spec = importlib.util.spec_from_file_location("_wave6e_package_delivery", pkg_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# 1. Canonical Frozen Facts Module (`episode_facts.py`) & Zero Drift
# ---------------------------------------------------------------------------
def test_episode_facts_is_frozen_and_canonical():
    facts = episode_facts.EPISODE_FACTS
    assert dataclasses.is_dataclass(facts)
    assert facts.ecommerce_sales_billions == 5.6
    assert facts.ecommerce_sales_ar == "5.6 مليار"
    assert facts.profit_tax_low_millions == 84
    assert facts.profit_tax_high_millions == 168
    assert facts.profit_tax_range_ar == "84–168 مليون"
    assert facts.impossible_tax_ceiling_millions == 840
    assert facts.impossible_tax_ceiling_ar == "840 مليون"
    assert facts.cash_outside_banks_percent == 94
    assert facts.cash_outside_banks_ar == "94%"

    with pytest.raises(dataclasses.FrozenInstanceError):
        facts.ecommerce_sales_billions = 5.5  # type: ignore[misc]

    for stale in episode_facts.STALE_FIGURES_FORBIDDEN:
        assert episode_facts.find_stale_figures(f"نص {stale} تجريبي") == [stale]


def test_zero_stale_figures_across_shorts_thumbnails_captions_and_metadata():
    targets = [
        REPO_ROOT / "videos" / "iraq-digital-govt" / "shorts" / "scene.py",
        REPO_ROOT / "pipeline" / "thumbnail_gen.py",
        SHORT_SRT,
        SHORT_VTT,
        DEFAULT_MANIFEST_JSON,
        METADATA_MD,
    ]
    for path in targets:
        assert path.is_file(), f"Missing target file: {path}"
        content = path.read_text(encoding="utf-8")
        stale = episode_facts.find_stale_figures(content)
        assert not stale, f"Stale pre-round-36 figure(s) {stale} found in {path}"

    # Canonical figures must be present across deliverables
    for path in (SHORT_SRT, SHORT_VTT, DEFAULT_MANIFEST_JSON, METADATA_MD):
        visible = strip_bidi_controls(path.read_text(encoding="utf-8"))
        assert episode_facts.ECOMMERCE_SALES_AR in visible, f"Missing 5.6 مليار in {path}"
        assert episode_facts.PROFIT_TAX_RANGE_AR in visible, f"Missing 84–168 مليون in {path}"


# ---------------------------------------------------------------------------
# 2. Headless Scene-Bound Shorts Captions & Netflix Arabic Compliance
# ---------------------------------------------------------------------------
def test_headless_class_caption_export_without_manim_instantiation():
    # Invoked directly on the scene class (zero ThreeDScene instantiation / OpenGL / Cairo)
    cues = IraqTrillionShortScene.build_caption_cues()
    assert len(cues) == 6
    assert cues[0].start_s == 0.0
    assert cues[-1].end_s == 25.0
    assert DEFAULT_RETENTION_BEATS[0].cue_text in cues[0].text

    # Every cue <= 7.0s, >= 0.833s, inter-cue gap >= 0.083s
    for idx, cue in enumerate(cues):
        dur = cue.end_s - cue.start_s
        assert 0.833 <= dur <= 7.0 + 1e-6, f"Cue {idx + 1} duration {dur:.3f}s out of [0.833, 7.0]"
        if idx + 1 < len(cues):
            gap = cues[idx + 1].start_s - cue.end_s
            assert gap >= 0.083 - 1e-6, f"Cue {idx + 1} gap {gap:.3f}s < 0.083s"

    vtt = IraqTrillionShortScene.export_captions_vtt(language="ar")
    srt = IraqTrillionShortScene.export_captions_srt()
    assert vtt.startswith("WEBVTT\nKind: captions\nLanguage: ar\n")
    assert "line:62% position:44% align:middle" in vtt
    assert validate_webvtt(vtt)["ok"]

    visible_srt = strip_bidi_controls(srt)
    assert episode_facts.ECOMMERCE_SALES_AR in visible_srt
    assert episode_facts.PROFIT_TAX_RANGE_AR in visible_srt
    assert not find_banned_disclaimers(visible_srt)


def test_all_catalog_shorts_export_netflix_compliant_captions(tmp_path):
    tpl_caps = _load_template_captions()
    for slug, entry in SHORTS_CATALOG.items():
        srt_p, vtt_p, n_cues, problems = build_video.generate_short_captions(
            scene_name=entry.scene_cls.__name__,
            out_dir=tmp_path / slug,
        )
        assert n_cues >= 5
        assert problems == [], f"{slug} caption validation failed: {problems}"
        assert validate_webvtt(vtt_p.read_text(encoding="utf-8"))["ok"]
        _, srt_probs = tpl_caps.validate_file(srt_p, max_cpl=28, max_cps=20.0)
        _, vtt_probs = tpl_caps.validate_file(vtt_p, max_cpl=28, max_cps=20.0)
        assert srt_probs == [] and vtt_probs == []


def test_committed_short_captions_match_25s_scene_and_pass_validators():
    tpl_caps = _load_template_captions()
    assert SHORT_SRT.is_file() and SHORT_VTT.is_file()

    vtt_text = SHORT_VTT.read_text(encoding="utf-8")
    srt_text = SHORT_SRT.read_text(encoding="utf-8")

    # Exact parity with headless scene export
    assert srt_text == IraqTrillionShortScene.export_captions_srt()
    assert vtt_text == IraqTrillionShortScene.export_captions_vtt(language="ar")

    # WebVTT validator + Netflix Arabic caps (<= 28 CPL, <= 20 CPS, <= 7.0s, >= 0.083s gap)
    vtt_check = validate_webvtt(vtt_text)
    assert vtt_check["ok"], f"WebVTT validation failed: {vtt_check['errors']}"

    srt_cues, srt_problems = tpl_caps.validate_file(SHORT_SRT, max_cpl=28, max_cps=20.0)
    vtt_cues, vtt_problems = tpl_caps.validate_file(SHORT_VTT, max_cpl=28, max_cps=20.0)
    assert srt_problems == [], f"Committed SRT violations: {srt_problems}"
    assert vtt_problems == [], f"Committed VTT violations: {vtt_problems}"
    assert srt_cues[0]["start"] == 0.0
    assert srt_cues[-1]["end"] == 25.0
    assert vtt_cues[-1]["end"] == 25.0
    # Ensure stale 52s long-form opening text is completely gone
    assert "بملتقى الثبات" not in srt_text
    assert "هيام الياسري" not in srt_text


def test_discover_default_package_files_includes_thumbnails_without_reserved_collision():
    pkg_mod = _load_package_delivery()
    files = build_video.discover_default_package_files(repo_root=REPO_ROOT)
    names = [p.name for p in files]

    assert "iraq_trillion_4k.png" in names
    assert "iraq_trillion_4k_variant_a.png" in names
    assert "iraq_trillion_4k_variant_b.png" in names
    assert "iraq_trillion_4k_variant_c.png" in names
    # Only thumbnails/manifest.json may be present (safely mapped to thumbnails_manifest.json);
    # no root deliver/manifest.json or checksums.sha256 collision.
    assert not any(p.name == "manifest.json" and p.parent.name != "thumbnails" for p in files)
    assert "checksums.sha256" not in names

    # Must pass template/scripts/package_delivery.py validate_package_files cleanly
    resolved = pkg_mod.validate_package_files(files)
    assert len(resolved) == len(files)


# ---------------------------------------------------------------------------
# 3. 3D Thumbnail Hero Upgrade, Strictly 2 Questions & Portable Manifest
# ---------------------------------------------------------------------------
def test_thumbnail_spec_forbids_third_badge_and_stale_figures(tmp_path):
    # highlight_badge field was completely removed from ThumbnailSpec
    with pytest.raises(TypeError, match="highlight_badge"):
        ThumbnailSpec(
            question_primary="تخلصك من الورق؟",
            question_secondary="لو ضرائب عالتوصيل؟",
            highlight_badge="شارة ممنوعة",  # type: ignore[call-arg]
            output_path=tmp_path / "bad.png",
            manifest_path=None,
        )

    # Stale pre-round-36 figures fail fast in validate()
    for stale_q in ("٥ مليارات مقابل ٨٢ مليون؟", "5.5 مليار مقابل 82.5 مليون؟"):
        with pytest.raises(ValueError, match="Stale pre-round-36"):
            ThumbnailSpec(
                question_primary=stale_q,
                question_secondary="وين تروح فلوسك بالضبط؟",
                output_path=tmp_path / "stale.png",
                manifest_path=None,
            ).validate()


def test_pil_kufi_render_text_has_zero_missing_glyphs():
    font = thumbnail_gen.load_noto_kufi_font(thumbnail_gen.resolve_noto_kufi_bold(), size=64)
    notdef = bytes(font.getmask("\uFFFF"))
    for spec in build_default_ab_specs():
        for raw in (spec.question_primary, spec.question_secondary):
            prepared = _prepare_pil_kufi_render_text(thumbnail_gen.normalize_arabic_thumbnail_text(raw))
            for ch in prepared:
                if ch.isspace():
                    continue
                mask = bytes(font.getmask(ch))
                assert mask != notdef and len(mask) > 0, (
                    f"Missing glyph (tofu) for {ch!r} (U+{ord(ch):04X}) in {prepared!r}"
                )


def test_deliverable_3d_thumbnails_and_portable_manifest():
    assert DEFAULT_MANIFEST_JSON.is_file()
    raw_json = DEFAULT_MANIFEST_JSON.read_text(encoding="utf-8")
    assert "/app/" not in raw_json, "Absolute container path leaked into deliver/thumbnails/manifest.json"
    assert "highlight_badge" not in raw_json, "Forbidden highlight_badge leaked into manifest.json"

    manifest = json.loads(raw_json)
    assert manifest["hero_render_mode"] == HERO_RENDER_MODE == "manim_3d"
    assert manifest["question_count"] == 2
    assert manifest["has_channel_logo"] is False
    assert manifest["bg_color"] == DARK_INDIGO
    assert manifest["width"] == THUMB_WIDTH == 3840
    assert manifest["height"] == THUMB_HEIGHT == 2160
    assert manifest["variant_count"] == 3
    assert set(manifest["rendered_boxes"].keys()) == {"question_primary", "question_secondary"}
    assert set(manifest["wcag_contrast"].keys()) == {"question_primary", "question_secondary"}

    seen_components: set[str] = set()
    for vid, vmeta in manifest["variants"].items():
        rel_path = vmeta["output_path"]
        assert not rel_path.startswith("/"), f"Non-portable absolute path for {vid}: {rel_path}"
        assert rel_path.startswith("deliver/thumbnails/"), f"Expected repo-relative path for {vid}: {rel_path}"
        full_path = REPO_ROOT / rel_path
        assert full_path.is_file(), f"Missing thumbnail file {full_path}"
        with Image.open(full_path) as im:
            assert im.size == (3840, 2160)

        assert vmeta["hero_render_mode"] == "manim_3d"
        assert vmeta["hero_three_d_component"] == HERO_THREE_D_COMPONENTS[vmeta["hero_style"]]
        seen_components.add(vmeta["hero_three_d_component"])
        assert vmeta["question_count"] == 2
        assert vmeta["has_channel_logo"] is False
        assert vmeta["bg_color"] == DARK_INDIGO
        assert "highlight_badge" not in vmeta
        assert "badge" not in vmeta["rendered_boxes"]
        assert vmeta["wcag_contrast"]["question_primary"] >= 4.5
        assert vmeta["wcag_contrast"]["question_secondary"] >= 4.5

    assert seen_components == {"institutional_plaque_3d", "radial_gauge_3d", "bar_chart_3d"}
    vc = manifest["variants"]["variant_c"]
    assert episode_facts.ECOMMERCE_SALES_AR in vc["question_primary"]
    assert episode_facts.PROFIT_TAX_RANGE_AR in vc["question_primary"]


# ---------------------------------------------------------------------------
# 4. Strict Engineering Gates: Explicit `timeout=` on all `subprocess.run` calls
# ---------------------------------------------------------------------------
def test_all_subprocess_run_calls_have_explicit_timeout():
    for rel in ("pipeline/build_video.py", "pipeline/thumbnail_gen.py"):
        path = REPO_ROOT / rel
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        run_calls = 0
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "run"
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "subprocess"
            ):
                run_calls += 1
                kw_names = {kw.arg for kw in node.keywords}
                assert "timeout" in kw_names, (
                    f"{rel}:{node.lineno} subprocess.run() is missing explicit timeout="
                )
        assert run_calls >= 1
