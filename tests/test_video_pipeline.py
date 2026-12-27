"""Comprehensive local sandbox test suite for the institutional Arabic Manim pipeline.

Run locally via: pytest -v tests/test_video_pipeline.py
(Heavy Manim/render tests are intentionally kept local to the sandbox, not GitHub Actions.)
"""
import importlib
import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
_repo_root_str = str(REPO_ROOT)
if _repo_root_str in sys.path:
    sys.path.remove(_repo_root_str)
sys.path.insert(0, _repo_root_str)


# ---------------------------------------------------------------------------
# 1. WCAG 2.2 AA & Theme Tokens
# ---------------------------------------------------------------------------

def test_theme_validate_palette_wcag():
    from pipeline import theme
    theme.validate_palette()
    assert theme.contrast_ratio(theme.C.TEXT, theme.C.BG) >= 4.5
    assert theme.contrast_ratio(theme.C.TEXT_MUTED, theme.C.BG) >= 4.5
    assert theme.contrast_ratio(theme.C.ACCENT, theme.C.BG) >= 4.5
    assert theme.contrast_ratio(theme.C.WARN, theme.C.BG) >= 4.5
    assert theme.contrast_ratio(theme.C.GOOD, theme.C.BG) >= 3.0
    assert theme.best_text_color("#12002B") == "#FFFFFF"
    assert theme.best_text_color("#FFF7E6") == "#0B0120"
    # Low-contrast foreground on dark indigo must be auto-corrected to pass WCAG AA
    fixed = theme.ensure_contrast("#1F083D", "#12002B")
    assert theme.wcag_ok(fixed, "#12002B")
    assert theme.HEADLINE_MAX_WIDTH == pytest.approx(10.4)


# ---------------------------------------------------------------------------
# 2. Arabic RTL Typography, Diacritics, Hamza/Dot Nesting & BiDi pct_num()
# ---------------------------------------------------------------------------

def test_arabic_text_diacritics_hamza_and_ba_dot():
    from pipeline import arabic_text

    # Optional diacritics stripped while hamza letters preserved
    mob = arabic_text.ar("إِنَّ الاقتِصادَ الرَّقمِيَّ بلا قانون", size=72)
    assert mob.width > 0
    assert len(mob.submobjects) > 0
    assert hasattr(mob, "_nested")
    assert hasattr(mob, "_legacy_glyph_map")

    # Rejects bare Latin digits without allow_latin=True
    with pytest.raises(ValueError):
        arabic_text.ar("نسبة 94")

    # Initial baa dot centering on «بلا»
    baa = arabic_text.ar("بلا", size=72)
    assert baa.width > 0

    # Clean text without anomalous marks still renders cleanly
    clean = arabic_text.ar("قرار", size=72)
    assert clean.width > 0


def test_bidi_immune_pct_num_and_shared_components():
    from pipeline import common

    pct = common.pct_num("94", size=120)
    # pct is VGroup(mark, digits) arranged RIGHT -> mark visually LEFT of digits
    mark, digits = pct.submobjects[0], pct.submobjects[1]
    assert mark.get_right()[0] < digits.get_left()[0], "% mark must sit visually left of digits"

    # Headline width cap 10.4
    hl = common.headline("عنوان طويل جداً لاختبار سقف العرض المؤسسي حتى لا يلامس الشعار أبداً", size=72)
    assert hl.width <= 10.41

    # Shared components/ package (and backwards-compatible common.py facade)
    import components
    assert components.pct_num is common.pct_num
    assert components.label_plate is common.label_plate
    assert components.make_photo_card is common.make_photo_card
    assert components.rtl_counter is common.rtl_counter

    ic = components.info_card("وزارة الاقتصاد الرقمي", subtitle="قرار 590 لسنة 2026", icon_name="building-fill")
    assert ic.width > 0 and ic.height > 0

    sc = components.stat_card("94", "عملة خارج المصارف", is_percent=True)
    assert sc.width > 0 and sc.height > 0

    cc = components.compare_card("الوعود المعلنة", "الواقع التشريعي")
    assert cc.width > 0

    chip = components.status_chip("بلا قانون برلماني", icon_name="exclamation-triangle-fill")
    assert chip.width > 0

    seal = components.institutional_seal("بلا قانون خاص", icon_name="exclamation-triangle-fill")
    assert seal.width > 0 and seal.height > 0

    dec = components.decree_card(
        kicker="قرار مجلس الوزراء",
        hero_prefix="قرار",
        hero_number="590",
        secondary_prefix="مع قرار نيابي",
        secondary_number="76",
        seal_text="بلا قانون خاص",
    )
    assert dec["card"].width > 0 and dec["hero"].width > 0 and dec["seal"].width > 0

    cnt = components.rtl_counter(4000, size=120)
    assert cnt._final_value == 4000
    bar_row = components.rtl_bar_row("العراق", 0.4642, value_text="46.42", is_percent=True)
    assert bar_row.width > 0
    ring = components.rtl_ring(0.4642, center_label="46.42")
    assert ring.width > 0
    waffle = components.rtl_waffle(15, total=100)
    assert waffle.width > 0

    # Shared STANDARDS.md components
    lbl = common.big("اختبار لوح", size=48)
    lp = common.label_plate(lbl)
    assert lp.width > lbl.width and lp.height > lbl.height

    p = common.pill(common.big("بطاقة", size=44), common.GOLD)
    assert p.width > 0

    bn = common.bottom_note("ملاحظة سفلية اختبارية داخل الهوامش الآمنة", y=-3.1)
    assert bn.width <= 12.0

    q = common.arabic_question(size=120)
    assert q.width > 0 and q.height > 0

    d = common.divider()
    assert d.width > 1.0 and d.height < 0.05

    sec = common.secondary_lines(["السطر الأول", "السطر الثاني"], common.GOLD)
    assert sec.width <= 4.51


# ---------------------------------------------------------------------------
# 3. Brand Logo (assets/brand/logo_nobg.svg) Loading & Placement
# ---------------------------------------------------------------------------

def test_brand_logo_svg_and_header():
    from pipeline import common

    assert common.LOGO_SVG.exists(), "assets/brand/logo_nobg.svg must exist"
    png_path = common._rasterize_logo_png()
    assert png_path is not None and png_path.exists()
    with Image.open(png_path) as im:
        assert im.mode == "RGBA"
        assert im.width >= 400 and im.height >= 400
        alpha = np.array(im)[:, :, 3]
        assert alpha.max() > 200, "Logo must have opaque pixels"
        assert alpha.min() == 0, "Logo must preserve transparent background"

    logo = common.header()
    assert logo.width == pytest.approx(1.32, rel=0.05)
    assert logo.z_index == 1000
    assert logo.get_left()[0] < -5.0 and logo.get_top()[1] > 2.5


# ---------------------------------------------------------------------------
# 4. Clean Imports of All 14 shots*.py & 14 anim*.py Modules
# ---------------------------------------------------------------------------

SHOT_MODULES = [
    "shots01_opening", "shots02_promises", "shots03_cloud", "shots04_money",
    "shots05_budget", "shots06_origin", "shots07_boycott", "shots08_structure",
    "shots09_science", "shots10_obstacles", "shots11_data", "shots12_supporters",
    "shots13_gtmi", "shots14_tests",
]

ANIM_MODULES = [
    "anim01_opening", "anim02_promises", "anim03_cloud", "anim04_money",
    "anim05_budget", "anim06_origin", "anim07_boycott", "anim08_structure",
    "anim09_science", "anim10_obstacles", "anim11_data", "anim12_supporters",
    "anim13_gtmi", "anim14_tests",
]


@pytest.mark.parametrize("mod_name", SHOT_MODULES + ANIM_MODULES)
def test_all_chapter_modules_import_cleanly(mod_name):
    mod = importlib.import_module(mod_name if "." in mod_name else f"chapters.{mod_name}")
    assert mod is not None


# ---------------------------------------------------------------------------
# 5. Media Resolution, Integrity & JSON Manifest (No IMAGE-SOURCES.md)
# ---------------------------------------------------------------------------

def test_all_media_assets_resolve_and_manifest_complete():
    from pipeline import media_selector

    discovered = media_selector.discover_referenced_assets()
    assert len(discovered) >= 91, f"Expected >= 91 image references, found {len(discovered)}"

    for rel_path in discovered:
        asset_file = media_selector.REAL_DIR / rel_path
        assert asset_file.exists(), f"Missing resolved asset: {rel_path}"
        with Image.open(asset_file) as im:
            assert im.width >= 400 and im.height >= 250, f"Invalid asset dimensions for {rel_path}: {im.size}"

    # User explicitly deleted IMAGE-SOURCES.md; ensure it is never recreated or referenced
    assert not (REPO_ROOT / "IMAGE-SOURCES.md").exists(), "IMAGE-SOURCES.md must NOT exist"
    assert not hasattr(media_selector, "IMAGE_SOURCES_MD")

    assert media_selector.MANIFEST_JSON.exists()
    manifest = json.loads(media_selector.MANIFEST_JSON.read_text(encoding="utf-8"))
    assert len(manifest) == len(discovered)


# ---------------------------------------------------------------------------
# 6. Security & Portability Checks
# ---------------------------------------------------------------------------

def test_security_domain_allowlist_and_no_hardcoded_home_paths():
    from pipeline import media_selector

    allowed = media_selector.load_allowed_domains()
    assert "commons.wikimedia.org" in allowed
    assert "upload.wikimedia.org" in allowed
    assert "www.nasa.gov" in allowed

    # Strict HTTPS allowlist enforcement
    assert media_selector.is_url_allowed("https://upload.wikimedia.org/wikipedia/commons/a/ab/Baghdad.jpg", allowed)
    assert not media_selector.is_url_allowed("http://upload.wikimedia.org/wikipedia/commons/a/ab/Baghdad.jpg", allowed)
    assert not media_selector.is_url_allowed("https://evil.example.com/photo.jpg", allowed)
    assert not media_selector.is_url_allowed("https://upload.wikimedia.org/shutterstock_watermark.jpg", allowed)
    assert not media_selector.is_metadata_clean("Sample photo", "Shutterstock watermarked", "CC-BY")

    # Zero hardcoded /home/, /Users/, or workspace/assets paths in repo Python files
    py_files = [
        p for p in list(REPO_ROOT.glob("*.py")) + list((REPO_ROOT / "components").glob("*.py"))
        if p.name not in ("qc_local.py",)
    ]
    for pf in py_files:
        txt = pf.read_text(encoding="utf-8")
        assert "workspace/assets" not in txt, f"Hardcoded workspace/assets in {pf}"
        assert not re.search(r"/(home|Users)/[a-zA-Z0-9_-]+/", txt), f"Hardcoded user path in {pf}"

    # Zero leftover IMAGE-SOURCES.md references across the entire repository
    scan_exts = {".py", ".md", ".txt", ".yml", ".yaml", ".json"}
    for f in REPO_ROOT.rglob("*"):
        if not f.is_file() or f.suffix not in scan_exts:
            continue
        rel = f.relative_to(REPO_ROOT).as_posix()
        if rel.startswith((".git/", "media/", "assets/real/graded/", ".pytest_cache/")):
            continue
        if rel.startswith(("tests/", "template/tests/")):
            continue
        content = f.read_text(encoding="utf-8", errors="ignore")
        assert "IMAGE-SOURCES.md" not in content, f"Leftover IMAGE-SOURCES.md reference in {rel}"


# ---------------------------------------------------------------------------
# 7. Captions & SEO Deliverables
# ---------------------------------------------------------------------------

def test_captions_and_seo_deliverables():
    from pipeline import build_video

    srt_orig_path = REPO_ROOT / "deliver" / "captions.ar.srt"
    vtt_orig_path = REPO_ROOT / "deliver" / "captions.ar.vtt"
    srt_backup = srt_orig_path.read_bytes() if srt_orig_path.exists() else None
    vtt_backup = vtt_orig_path.read_bytes() if vtt_orig_path.exists() else None
    try:
        srt, vtt, n_cues, problems = build_video.generate_captions()
        assert srt.exists() and vtt.exists()
        assert n_cues > 50
        assert len(problems) == 0, f"Netflix Arabic caption rule violations: {problems[:5]}"
    finally:
        if srt_backup is not None:
            srt_orig_path.write_bytes(srt_backup)
        if vtt_backup is not None:
            vtt_orig_path.write_bytes(vtt_backup)

    seo = (REPO_ROOT / "deliver" / "metadata_seo.md").read_text(encoding="utf-8")
    assert "#12002B" in seo
    assert "00:00" in seo
    assert "GTMI" in seo
    # Never mention AI disclosure in video-facing outputs
    assert "AI-generated" not in seo
    assert "بالذكاء الاصطناعي" not in seo
    assert "IMAGE-SOURCES.md" not in seo


# ---------------------------------------------------------------------------
# 7b. 7th Loop Audio/Voiceover Sync, SFX, Loudness Master & Vertical Shorts
# ---------------------------------------------------------------------------

def test_audio_voiceover_sync_sfx_and_mastering_hooks(tmp_path):
    from pipeline import audio_master

    # 1. Word-cue voiceover alignment hook
    sample_words = [
        {"word": "وزير", "start": 0.15, "end": 0.45},
        {"word": "الاقتصاد", "start": 0.46, "end": 0.95},
        {"word": "الرقمي", "start": 0.96, "end": 1.40},
        {"word": "وعد", "start": 1.45, "end": 1.80},
    ]
    words_file = tmp_path / "words.json"
    words_file.write_text(json.dumps(sample_words, ensure_ascii=False), encoding="utf-8")
    sample_script = tmp_path / "script.txt"
    sample_script.write_text("وزير الاقتصاد الرقمي وعد\n", encoding="utf-8")
    ledger, out_ledger = audio_master.align_voiceover_cues(
        words_file, script_path=sample_script, audio_duration=2.0,
        out_ledger=tmp_path / "ledger.json",
    )
    assert out_ledger.exists()
    assert ledger["starts"][0] == pytest.approx(0.15, abs=0.01)

    # 2. SFX timeline hook
    payload, out_tl = audio_master.build_sfx_timeline(
        [{"t": 12.5, "preset": "hero_pop"}, {"t": 0.5, "preset": "transition"}],
        out_path=tmp_path / "sfx.timeline.json",
    )
    assert out_tl.exists()
    assert [s["t"] for s in payload["sounds"]] == [0.5, 12.5]

    # 3. Vertical Shorts captions (<=28 CPL)
    srt_s, vtt_s, n_short, short_problems = audio_master.generate_short_captions(
        out_dir=tmp_path, max_sec=45.0, max_cpl=28,
    )
    assert srt_s.exists() and vtt_s.exists()
    assert n_short > 5
    assert len(short_problems) == 0, f"Short caption violations: {short_problems[:5]}"

    # 4. Loudness mastering (YouTube -14 LUFS / ProRes archive) & Vertical Short FFmpeg hooks
    fin_cmd = audio_master.build_finalize_cmd(
        "silent.mp4", "narration_iq.wav", "master_4k60.mp4",
        timeline_path=out_tl, standard="youtube", codec="h264",
    )
    assert "--standard" in fin_cmd and "youtube" in fin_cmd
    assert "--timeline" in fin_cmd

    short_cmd = audio_master.build_vertical_short_cmd(
        "master_4k60.mp4", "short_1080x1920.mp4", subtitles_srt=srt_s,
    )
    assert "1080:1920" in " ".join(short_cmd)
    assert "MarginV=260" in " ".join(short_cmd)


# ---------------------------------------------------------------------------
# 7c. Loop 8 Root-Level Architecture & Zero Surface-Patch Guards
# ---------------------------------------------------------------------------

def test_root_level_architecture_zero_surface_patches():
    from chapters import anim01_opening
    from chapters import anim05_budget
    from chapters import anim06_origin
    from chapters import anim07_boycott
    from pipeline import common
    import components
    from pipeline import realmedia
    from chapters import shots02_promises
    from chapters import shots05_budget
    from chapters import shots11_data
    from chapters import shots13_gtmi

    # 1. Unified PIL grading & shadow layer shared between realmedia and components.plates
    assert realmedia._shadow_layer is components.shadow_layer
    assert realmedia._rounded_mask is components.rounded_mask
    assert realmedia._assemble is components.assemble_rgba
    assert realmedia._grade is components.grade_image
    assert realmedia._vignette is components.vignette_image
    assert realmedia._scrim is components.scrim_image

    # 2. Unified WordCuedScene base class across word-cued chapters
    for mod, cls_name in (
        (anim01_opening, "Chapter01"),
        (anim05_budget, "Chapter05"),
        (anim06_origin, "Chapter06"),
        (anim07_boycott, "Chapter07"),
    ):
        assert issubclass(getattr(mod, cls_name), common.WordCuedScene)

    # 3. Unified sweepable RTL charts in components.charts shared by shots13_gtmi
    assert shots13_gtmi.hbar is components.rtl_hbar_sweep
    assert shots13_gtmi.ring is components.rtl_ring_sweep
    assert shots13_gtmi.waffle is components.rtl_waffle_grid
    assert shots13_gtmi.column is components.rtl_column_sweep
    grp, fill0, fill1 = components.rtl_hbar_sweep(63.88, common.GOLD, (0, 0))
    assert fill1.width > fill0.width and grp.width > 0
    trk, l0, l1 = components.rtl_ring_sweep(36.31, common.TEAL, (0, 0))
    assert trk.width > 0 and l0 is not None and l1 is not None
    wf = components.rtl_waffle_grid(25.04, common.CORAL, (0, 0))
    assert wf.width > 0
    ctrk, c0, c1 = components.rtl_column_sweep(99.64, common.GREEN, 0.0)
    assert c1.height > c0.height and ctrk.height > 0

    # 4. Direct FA Pro duotone icon loading + reusable emblem_medallion & icon_divider
    med = components.emblem_medallion("scale-balanced", color=common.GOLD)
    assert med.width > 0 and med.height > 0
    div = components.icon_divider("oil-well", color=common.GOLD)
    assert div.width > 0 and div.height > 0
    dc = components.decree_card(
        kicker="قرار مجلس الوزراء", kicker_icon="landmark",
        hero_prefix="قرار", hero_number="590", hero_emblem="scale-balanced",
        seal_text="بلا قانون خاص", seal_icon="ban",
    )
    assert dc["card"].width > 0 and dc["hero"].width > 0 and dc["seal"].width > 0

    # 4. Zero per-shot duplicates of _nest_ba_dot, pct_mark, qmark, _transition, _reveal_text
    assert not hasattr(shots02_promises, "_nest_ba_dot")
    assert shots02_promises.qmark is components.qmark
    assert shots05_budget.pct_mark is components.pct_mark
    assert shots05_budget.qmark is components.qmark
    assert shots11_data._transition is components.transition_plate
    assert shots11_data._reveal_text is components.reveal_text

    # 5. Lightweight single-arc gradient in realmedia.gauge_dynamic (replaces heavy 60-arc loop)
    g_dyn = realmedia.gauge_dynamic((0, 0), 1.8, 46.42, common.GOLD, "#6B3800", "#FFF3D6")
    assert 3 <= len(g_dyn.submobjects) <= 6

    # 6. Zero deprecated Manim .set_width() / .set_height() calls in components/ and realmedia.py
    for core_file in list((REPO_ROOT / "components").glob("*.py")) + [REPO_ROOT / "pipeline" / "realmedia.py"]:
        src = core_file.read_text(encoding="utf-8")
        assert not re.search(r"\.set_(width|height)\(", src), (
            f"Deprecated .set_width/.set_height call found in {core_file.relative_to(REPO_ROOT)}"
        )


def test_step2_shots_common_architecture_and_3d_guards():
    """Enforce Step 2 DAG purity, canonical asset paths, theme tokens, kinetic motion & 3D/icon upgrades."""
    import ast

    shot_files = [REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / f"{name}.py" for name in SHOT_MODULES]
    targets = shot_files + [REPO_ROOT / "pipeline" / "common.py"]
    keep_exports = {
        "videos/iraq-digital-govt/chapters/shots02_promises.py": {"W", "H", "qmark"},
        "videos/iraq-digital-govt/chapters/shots05_budget.py": {"W", "H", "pct_mark", "qmark"},
        "videos/iraq-digital-govt/chapters/shots11_data.py": {"W", "H", "_transition", "_reveal_text"},
        "videos/iraq-digital-govt/chapters/shots13_gtmi.py": {"hbar", "ring", "waffle", "column"},
        "pipeline/common.py": None,  # facade exports all
    }
    hex_re = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b")
    dep_typing = {"List", "Dict", "Tuple", "Set", "Optional", "Union", "FrozenSet"}

    for pf in targets:
        src = pf.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(pf))
        used = {
            node.id for node in ast.walk(tree)
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
        }
        keep = keep_exports.get(str(pf.relative_to(REPO_ROOT)), set())

        # 1. Zero cross-chapter shots*.py imports, zero unused imports, zero deprecated typing aliases
        for node in tree.body:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("shots"), (
                        f"Cross-chapter import `{alias.name}` in {pf.name}"
                    )
                    bound = alias.asname or alias.name.split(".")[0]
                    if keep is not None:
                        assert bound in used or bound in keep, f"Unused import `{bound}` in {pf.name}"
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                assert not mod.startswith("shots"), (
                    f"Cross-chapter import `from {mod}` in {pf.name}"
                )
                if mod == "typing":
                    for alias in node.names:
                        assert alias.name not in dep_typing, (
                            f"Deprecated typing alias `{alias.name}` in {pf.name}"
                        )
                for alias in node.names:
                    bound = alias.asname or alias.name
                    if keep is not None:
                        assert bound in used or bound in keep, f"Unused import `{bound}` in {pf.name}"

        # 2. Zero relative `../` asset references and zero raw hardcoded #RGB/#RRGGBB hex literals
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                assert "../" not in node.value, (
                    f"Relative `../` asset reference at {pf.name}:{node.lineno}: {node.value!r}"
                )
                assert not hex_re.search(node.value), (
                    f"Hardcoded hex color literal at {pf.name}:{node.lineno}: {node.value!r}"
                )

        # 3. Zero deprecated .set_width() / .set_height() calls
        assert not re.search(r"\.set_(width|height)\(", src), (
            f"Deprecated .set_width/.set_height call found in {pf.name}"
        )

    # 4. Zero FadeIn on text in shots07_boycott.py
    s07_src = (REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / "shots07_boycott.py").read_text(encoding="utf-8")
    assert "FadeIn(" not in s07_src, "shots07_boycott.py must not use FadeIn on Arabic text"

    # 5. Zero static wait(> 1.0) calls in shots11_data.py and shots14_tests.py
    for fname in ("videos/iraq-digital-govt/chapters/shots11_data.py", "videos/iraq-digital-govt/chapters/shots14_tests.py"):
        stree = ast.parse((REPO_ROOT / fname).read_text(encoding="utf-8"), filename=fname)
        for node in ast.walk(stree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "wait"
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, (int, float))
            ):
                assert node.args[0].value <= 1.0, (
                    f"Static wait({node.args[0].value}) > 1.0s at {fname}:{node.lineno}"
                )

    # 6. Canonical asset path containment helper rejects traversal
    import components.plates as plates
    real_dir = REPO_ROOT / "assets" / "real"
    resolved, rel_posix = plates.resolve_canonical_asset_path(real_dir, "ch02_04", "ch02_04/baghdad_aerial.jpg")
    assert resolved.is_relative_to(real_dir.resolve())
    assert rel_posix == "ch02_04/baghdad_aerial.jpg"
    with pytest.raises(ValueError):
        plates.resolve_canonical_asset_path(real_dir, "ch02_04", "../etc/passwd")

    # 7. Upgraded shots wire true 3D components and bundled SVG icons
    expected_3d_hooks = {
        "videos/iraq-digital-govt/chapters/shots05_budget.py": ("radial_gauge_3d", "load_icon"),
        "videos/iraq-digital-govt/chapters/shots08_structure.py": ("orbital_network_3d", "building_tower_3d", "load_icon"),
        "videos/iraq-digital-govt/chapters/shots11_data.py": ("institutional_plaque_3d", "load_icon"),
        "videos/iraq-digital-govt/chapters/shots13_gtmi.py": ("bar_chart_3d", "institutional_plaque_3d", "load_icon"),
        "videos/iraq-digital-govt/chapters/shots14_tests.py": ("institutional_plaque_3d", "load_icon"),
    }
    for fname, tokens in expected_3d_hooks.items():
        txt = (REPO_ROOT / fname).read_text(encoding="utf-8")
        for tok in tokens:
            assert tok in txt, f"Expected 3D/icon upgrade `{tok}` in {fname}"


def test_instant_merge_workflow_hardening():
    import subprocess

    wf_path = REPO_ROOT / ".github" / "workflows" / "instant-merge.yml"
    assert wf_path.exists(), ".github/workflows/instant-merge.yml must exist"
    wf_text = wf_path.read_text(encoding="utf-8")

    # Required structural hardening guarantees
    for required in (
        "concurrency:",
        "pull-requests: write",
        "contents: write",
        "set -euo pipefail",
        "--match-head-commit",
        "BEHIND",
        "update-branch",
        "CONFLICTING",
        "allow_squash_merge",
        "allow_merge_commit",
        "--auto",
    ):
        assert required in wf_text, f"Missing workflow hardening token: {required}"

    # Extract bash run block and validate syntax via `bash -n`
    m = re.search(r"run:\s*\|\n((?:[ \t]+.*\n|\n)+)", wf_text)
    assert m is not None, "Could not locate bash run block in instant-merge.yml"
    raw_lines = m.group(1).splitlines()
    non_empty = [ln for ln in raw_lines if ln.strip()]
    indent = min(len(ln) - len(ln.lstrip(" ")) for ln in non_empty)
    script = "\n".join(ln[indent:] if len(ln) >= indent else "" for ln in raw_lines) + "\n"
    res = subprocess.run(["bash", "-n"], input=script, text=True, capture_output=True)
    assert res.returncode == 0, f"Bash syntax error in instant-merge.yml: {res.stderr}"


# ---------------------------------------------------------------------------
# 8. Modified-Shot-Only Visual Verification & Manim Smoke Render Verification
# ---------------------------------------------------------------------------

def test_modified_shot_detection_and_filtering(monkeypatch, tmp_path):
    from pipeline import build_video
    from pipeline import qc_local

    # 1. AST shot discovery covers all 14 shots*.py modules
    by_name, by_file = build_video.discover_shot_classes()
    assert len(by_file) == 14
    assert len(by_name) >= 100
    assert by_name["S01Hook"][0] == "videos/iraq-digital-govt/chapters/shots01_opening.py"
    assert by_name["S02NoLaw"][0] == "videos/iraq-digital-govt/chapters/shots01_opening.py"
    assert by_name["S105Engagement25"][0] == "videos/iraq-digital-govt/chapters/shots13_gtmi.py"

    # 2. Single-shot diff hunk maps ONLY to the modified shot, never untouched shots
    s02_file, s02_start, s02_end = by_name["S02NoLaw"]
    s02_mid = (s02_start + s02_end) // 2
    single_shot_diff = (
        f"diff --git a/{s02_file} b/{s02_file}\n"
        f"--- a/{s02_file}\n"
        f"+++ b/{s02_file}\n"
        f"@@ -{s02_mid},1 +{s02_mid},2 @@\n"
        "+        self.wait(0.2)\n"
    )
    detected = build_video.parse_git_diff_modified_shots(single_shot_diff, by_file)
    assert detected == [("videos/iraq-digital-govt/chapters/shots01_opening.py", "S02NoLaw")]

    # 3. Pure deletion hunk (count=0) still maps to the enclosing shot class
    s105_file, s105_start, s105_end = by_name["S105Engagement25"]
    s105_mid = (s105_start + s105_end) // 2
    deletion_diff = (
        f"diff --git a/{s105_file} b/{s105_file}\n"
        f"--- a/{s105_file}\n"
        f"+++ b/{s105_file}\n"
        f"@@ -{s105_mid},2 +{s105_mid},0 @@\n"
        "-        pass\n"
    )
    assert build_video.parse_git_diff_modified_shots(deletion_diff, by_file) == [
        ("videos/iraq-digital-govt/chapters/shots13_gtmi.py", "S105Engagement25")
    ]

    # 4. Non-shot file diffs return empty list (never trigger untouched shot renders)
    non_shot_diff = (
        "diff --git a/README.md b/README.md\n"
        "--- a/README.md\n"
        "+++ b/README.md\n"
        "@@ -1,1 +1,2 @@\n"
        "+# updated\n"
    )
    assert build_video.parse_git_diff_modified_shots(non_shot_diff, by_file) == []

    # 5. Module-level edit in videos/iraq-digital-govt/chapters/shots03_cloud.py affects only its classes
    mod_level_diff = (
        "diff --git a/videos/iraq-digital-govt/chapters/shots03_cloud.py b/videos/iraq-digital-govt/chapters/shots03_cloud.py\n"
        "--- a/videos/iraq-digital-govt/chapters/shots03_cloud.py\n"
        "+++ b/videos/iraq-digital-govt/chapters/shots03_cloud.py\n"
        "@@ -1,1 +1,2 @@\n"
        "+# module-level tweak\n"
    )
    mod_hits = build_video.parse_git_diff_modified_shots(mod_level_diff, by_file)
    assert len(mod_hits) == len(by_file["videos/iraq-digital-govt/chapters/shots03_cloud.py"])
    assert all(f == "videos/iraq-digital-govt/chapters/shots03_cloud.py" for f, _ in mod_hits)

    # 6. resolve_smoke_targets respects --shots, --modified-only, and --all-smoke
    assert build_video.resolve_smoke_targets(shots="S02NoLaw") == [
        ("videos/iraq-digital-govt/chapters/shots01_opening.py", "S02NoLaw", "smoke_S02NoLaw.png")
    ]
    with pytest.raises(ValueError, match="Unknown shot class"):
        build_video.resolve_smoke_targets(shots="S999NonExistent")

    monkeypatch.setattr(build_video, "detect_modified_shots", lambda base_ref=None, repo_root=None: [])
    assert build_video.resolve_smoke_targets(modified_only=True) == []
    assert build_video.resolve_smoke_targets(modified_only=False) == build_video.DEFAULT_SMOKE_TARGETS

    # 7. render_smoke_stills invokes Manim 0 times when no shots were modified
    invoked = []
    monkeypatch.setattr(build_video.subprocess, "run", lambda cmd, **kw: invoked.append(cmd))
    assert build_video.render_smoke_stills(out_dir=tmp_path, modified_only=True) == []
    assert invoked == []

    # 8. qc_local CLI env wiring defaults to modified-only and supports --shots / --all-smoke
    env_default = qc_local.build_qc_env(base_env={})
    assert env_default["MANIM_SMOKE_MODIFIED_ONLY"] == "1"
    assert "MANIM_SMOKE_SHOTS" not in env_default

    env_shots = qc_local.build_qc_env(shots=["S02NoLaw,S105Engagement25"], base_env={})
    assert env_shots["MANIM_SMOKE_SHOTS"] == "S02NoLaw,S105Engagement25"
    assert env_shots["MANIM_SMOKE_MODIFIED_ONLY"] == "0"

    env_all = qc_local.build_qc_env(all_smoke=True, base_env={})
    assert env_all["MANIM_SMOKE_MODIFIED_ONLY"] == "0"
    assert "MANIM_SMOKE_SHOTS" not in env_all


def test_manim_smoke_render_frames():
    import os
    from pipeline import build_video

    explicit_shots = build_video.parse_shot_list(os.environ.get("MANIM_SMOKE_SHOTS", ""))
    modified_only = os.environ.get("MANIM_SMOKE_MODIFIED_ONLY", "1").strip().lower() not in ("0", "false", "no")
    base_ref = os.environ.get("MANIM_SMOKE_BASE_REF") or None

    paths = build_video.render_smoke_stills(
        out_dir=Path("/tmp"),
        shots=explicit_shots or None,
        modified_only=modified_only if not explicit_shots else False,
        base_ref=base_ref,
    )
    if not paths and modified_only and not explicit_shots:
        pytest.skip("No modified shots detected; skipping untouched smoke renders.")

    assert len(paths) >= 1
    for p in paths:
        assert p.exists()
        with Image.open(p) as im:
            assert im.size == (1280, 720), f"Unexpected frame size: {im.size}"
            arr = np.asarray(im.convert("RGB"))
            # Frame must not be solid black
            assert arr.mean() > 15.0, f"Frame {p.name} appears black (mean={arr.mean():.1f})"
            assert arr.std() > 15.0, f"Frame {p.name} lacks visual contrast (std={arr.std():.1f})"
            # Top-left logo region must contain visible non-background pixels
            logo_crop = arr[10:150, 10:190]
            assert logo_crop.max() > 90, f"Top-left logo missing or invisible in {p.name}"
