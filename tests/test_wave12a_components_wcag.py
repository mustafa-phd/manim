"""Wave 12A tests: 3D components, mobile WCAG 2.2 AA contrast, frame linter,
focus pushes/audio padding, warm plate caching, resolution-aware builds, and SVG security.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
from unittest.mock import patch

import manim as m
import pytest
from PIL import Image

from components import arabic, badges, cards, charts, icons, layout, plates, realmedia, sync, three_d
from components.tokens import C, MIN_FONT_SIZE, contrast_ratio


# ---------------------------------------------------------------------------
# 1. 3D Cards, Plaques & Charts WCAG 2.2 AA Contrast + Mobile Readability
# ---------------------------------------------------------------------------


def test_institutional_plaque_3d_wcag_on_cream_and_dark_slabs():
    """institutional_plaque_3d trims & slabs meet WCAG 2.2 SC 1.4.11 on both dark and cream slabs."""
    for slab_bg in (C.SURFACE, C.BG, C.CREAM):
        plaque = three_d.institutional_plaque_3d(
            "قرار حكومي",
            subtitle="تحول رقمي",
            width=5.6,
            height=2.6,
            accent=C.GOLD,
            body_color=slab_bg,
        )
        # First trim submobject is top_trim (never a transparent front_border)
        top_trim = plaque.trim.submobjects[0]
        trim_hex = top_trim.get_fill_color().to_hex().upper()
        assert contrast_ratio(trim_hex, slab_bg) >= 3.0, (
            f"Plaque trim {trim_hex} on {slab_bg} failed WCAG 1.4.11"
        )
        assert contrast_ratio(trim_hex, C.BG) >= 3.0, (
            f"Plaque trim {trim_hex} on C.BG failed WCAG 1.4.11"
        )
        # Main slab must have zero wireframe bleed (stroke_width == 0)
        main_slab = plaque.slab.submobjects[0]
        assert float(main_slab.get_stroke_width()) == 0.0
        slab_stroke_hex = main_slab.get_stroke_color().to_hex().upper()
        assert slab_stroke_hex != "#FFFFFF"


def test_tilted_rtl_column_and_bar_chart_3d_no_wireframe_and_callout_clearance():
    """Tilted 3D bars have zero wireframe bleed and callouts clear the cream top cap."""
    col = charts.rtl_column(
        0.85,
        width=1.1,
        max_height=3.6,
        color=C.GOLD,
        label="الإنفاق",
        value_text="85%",
        is_percent=True,
        depth=0.5,
        tilt_deg=-12,
    )
    val_mob = col.submobjects[0]
    bar_grp = col.submobjects[1]
    for mob in bar_grp.get_family():
        if isinstance(mob, m.Prism):
            assert float(mob.get_stroke_width()) == 0.0
            assert float(mob.get_fill_opacity()) == pytest.approx(1.0)
    # Value callout must sit cleanly above the tilted bar/cap top
    assert val_mob.get_bottom()[1] > bar_grp.get_top()[1] + 0.05

    chart3d = three_d.bar_chart_3d(
        [4.2, 2.8, 3.5],
        labels=["بغداد", "البصرة", "أربيل"],
        colors=[C.GOLD, C.TEAL, C.CORAL],
        max_value=5.0,
        max_height=3.2,
    )
    plinth_trim_hex = chart3d.base.submobjects[-1].get_fill_color().to_hex().upper()
    assert contrast_ratio(plinth_trim_hex, C.SURFACE_DEEP) >= 3.0
    assert contrast_ratio(plinth_trim_hex, C.BG) >= 3.0
    for val_mob, bar_mob in zip(chart3d.callouts, chart3d.bars):
        assert val_mob.get_bottom()[1] > bar_mob.get_top()[1] + 0.02


def test_cards_and_charts_enforce_mobile_min_font_size():
    """info_card, decree_card, and rtl_hbar_sweep enforce >= 38pt mobile font floor."""
    ic = cards.info_card("عنوان رئيسي", "تفصيل واضح", accent=C.GOLD, width=5.6)
    for sub in ic.get_family():
        if isinstance(sub, (m.Text, m.MarkupText)):
            assert sync.effective_font_size_for_mobject(sub) >= MIN_FONT_SIZE - 1e-6

    dc = cards.decree_card(
        kicker="قرار حكومي",
        hero_prefix="التحول الرقمي",
        hero_number="84%",
        secondary_prefix="من",
        secondary_number="100",
    )
    for sub in dc["card"].get_family():
        if isinstance(sub, (m.Text, m.MarkupText)):
            assert sync.effective_font_size_for_mobject(sub) >= MIN_FONT_SIZE - 1e-6

    hb_res = charts.rtl_hbar_sweep(72, C.TEAL, (0.0, 0.0), scale=True)
    hb = hb_res[0] if isinstance(hb_res, tuple) else hb_res
    for sub in hb.get_family():
        if isinstance(sub, (m.Text, m.MarkupText)):
            assert sync.effective_font_size_for_mobject(sub) >= MIN_FONT_SIZE - 1e-6


# ---------------------------------------------------------------------------
# 2. Strengthened Frame Linter, Contrast & SMPTE Safe Margins
# ---------------------------------------------------------------------------


class _HeadlessSyncScene(sync.SyncedChapterScene):
    """Lightweight SyncedChapterScene subclass for deterministic headless unit tests."""

    def __init__(self):
        super().__init__()
        self._ensure_sync_state()
        self.played: list[tuple[int, float]] = []
        self.waited: list[float] = []

    def play(self, *anims, run_time=1.0, **kwargs):
        self.played.append((len(anims), float(run_time)))
        self.renderer.time += float(run_time)

    def wait(self, duration=1.0, **kwargs):
        self.waited.append(float(duration))
        self.renderer.time += float(duration)


def test_linter_catches_raw_scale_to_fit_bypass_after_fit():
    """effective_font_size_for_mobject detects raw .scale_to_fit_width() shrinking below 38pt."""
    txt = arabic.ar("نص عربي واضح", size=44, color=C.CREAM)
    layout.fit(txt, 6.0)
    assert sync.effective_font_size_for_mobject(txt) >= 40.0

    # Raw scale bypass shrinks visual height to < 50% -> effective pt drops below 38pt
    txt.scale_to_fit_width(txt.width * 0.45)
    eff = sync.effective_font_size_for_mobject(txt)
    assert eff < MIN_FONT_SIZE

    scene = _HeadlessSyncScene()
    scene.add(txt)
    issues = scene.lint_frame(min_font_size=MIN_FONT_SIZE, require_logo=False, strict=False)
    assert any(i["kind"] == "font_too_small" for i in issues)


def test_linter_catches_photo_backed_text_contrast_failure_and_passes_with_plaque(tmp_path):
    """Light text directly on a bright photo fails contrast lint; dark plaque fixes it."""
    bright_photo = tmp_path / "bright.png"
    Image.new("RGB", (640, 360), (242, 240, 235)).save(bright_photo)

    scene_bad = _HeadlessSyncScene()
    bg_img = m.ImageMobject(str(bright_photo))
    bg_img.scale_to_fit_width(m.config.frame_width)
    txt_bad = arabic.ar("عنوان على صورة فاتحة", size=46, color=C.CREAM)
    txt_bad.move_to(m.ORIGIN)
    scene_bad.add(bg_img, txt_bad)

    issues_bad = scene_bad.lint_frame(require_logo=False, strict=False)
    assert any(i["kind"] == "low_contrast" for i in issues_bad), (
        f"Expected low_contrast on bright photo, got {issues_bad}"
    )

    # Adding a dark opaque plaque behind the text resolves contrast
    scene_good = _HeadlessSyncScene()
    bg_img2 = m.ImageMobject(str(bright_photo))
    bg_img2.scale_to_fit_width(m.config.frame_width)
    plaque = m.RoundedRectangle(
        width=txt_bad.width + 0.8,
        height=txt_bad.height + 0.6,
        corner_radius=0.16,
        fill_color=C.SURFACE_DEEP,
        fill_opacity=0.95,
        stroke_width=0,
    ).move_to(m.ORIGIN)
    txt_good = arabic.ar("عنوان على لوحة داكنة", size=46, color=C.CREAM).move_to(m.ORIGIN)
    scene_good.add(bg_img2, plaque, txt_good)

    issues_good = scene_good.lint_frame(require_logo=False, strict=False)
    assert not any(i["kind"] == "low_contrast" for i in issues_good), (
        f"Unexpected low_contrast with dark plaque: {issues_good}"
    )


def test_linter_catches_caption_zone_collision_and_smpte_margin_breach():
    """lint_frame flags bottom caption-zone collisions and SMPTE safe-margin breaches."""
    scene = _HeadlessSyncScene()
    low_txt = arabic.ar("نص داخل منطقة الترجمة", size=42, color=C.CREAM)
    low_txt.move_to([0.0, sync.CAPTION_ZONE_Y_16_9 - 0.35, 0.0])
    edge_txt = arabic.ar("نص خارج الهامش الآمن", size=42, color=C.CREAM)
    edge_txt.move_to([m.config.frame_width / 2.0 - 0.1, 1.5, 0.0])
    scene.add(low_txt, edge_txt)

    issues = scene.lint_frame(check_caption_zone=True, require_logo=False, strict=False)
    kinds = {i["kind"] for i in issues}
    assert "caption_zone_collision" in kinds
    assert "outside_smpte_safe" in kinds


# ---------------------------------------------------------------------------
# 3. Focus Pushes & Audio Padding
# ---------------------------------------------------------------------------


def test_camera_focus_push_skips_unsafe_one_way_push_and_sweeps_stale_hud():
    """camera_focus_push refuses one-way push when restore=True doesn't fit budget."""
    sc = _HeadlessSyncScene()

    # Tight remaining budget (0.02s < 2*dt at 60fps) with restore=True -> must NOT push one-way
    rec = sc.camera_focus_push(
        phi_deg=55.0,
        theta_deg=-35.0,
        run_time=0.75,
        restore=True,
        max_budget=0.02,
    )
    assert rec["mode"] == "budget_skipped"
    assert rec["elapsed_s"] == 0.0
    assert sc.played == []
    assert sc._camera_dirty is False

    # Sufficient budget -> pushes and restores cleanly
    rec_ok = sc.camera_focus_push(
        phi_deg=55.0,
        theta_deg=-35.0,
        run_time=0.40,
        restore=True,
        max_budget=1.50,
    )
    assert rec_ok["mode"] == "three_d_camera"
    assert rec_ok["elapsed_s"] > 0.0
    assert len(sc.played) == 2
    assert sc._camera_dirty is False

    # Stale HUD tracking gets pruned on sweep
    stale = m.Dot()
    sc._fixed_hud_mobjects.append(stale)
    sc._sweep_leaked_mobjects(preserve_prev_group=False)
    assert stale not in sc._fixed_hud_mobjects


def test_pad_to_audio_duration_uses_static_hold_guard():
    """pad_to_audio_duration splits long tail holds via _wait_with_static_hold_guard."""
    sc = _HeadlessSyncScene()
    sc.audio_duration = 8.0
    sc.is_last_chapter = True
    sc.renderer.time = 1.0
    sc.add(arabic.ar("اختبار الصوت", size=44, color=C.CREAM))

    padded = sc.pad_to_audio_duration()
    assert padded == pytest.approx(7.0, abs=0.1)
    assert sc.now == pytest.approx(8.0, abs=0.1)
    # 7.0s tail exceeds MAX_STATIC_HOLD_SEC (4.0s) -> must insert subtle keep-alive motion
    assert len(sc.played) >= 1


# ---------------------------------------------------------------------------
# 4. Warm Plate Caching, Resolution-Aware Builds & Collision-Free Keys
# ---------------------------------------------------------------------------


def test_warm_cache_hit_avoids_rehashing_source_file(tmp_path):
    """Warm cache hits on unchanged source files perform zero extra SHA-256 file hashes."""
    real_root = tmp_path / "real"
    sub = real_root / "ch_test"
    sub.mkdir(parents=True)
    photo = sub / "sample.jpg"
    Image.new("RGB", (640, 360), (40, 80, 120)).save(photo, quality=90)

    plates.clear_fingerprint_cache()
    real_sha256 = hashlib.sha256
    hash_calls = 0

    def _counting_sha256(*args, **kwargs):
        nonlocal hash_calls
        hash_calls += 1
        return real_sha256(*args, **kwargs)

    # 1. Direct _source_fingerprint warm-cache verification
    with patch("components.plates.hashlib.sha256", side_effect=_counting_sha256):
        fp1 = plates._source_fingerprint(photo)
        assert hash_calls == 1
        # Repeated warm lookup: ZERO extra SHA-256 calls!
        fp2 = plates._source_fingerprint(photo)
        assert fp2 == fp1
        assert hash_calls == 1
        # os.utime() triggers one re-hash and returns identical content fingerprint
        os.utime(photo, None)
        fp3 = plates._source_fingerprint(photo)
        assert fp3 == fp1
        assert hash_calls == 2

    # 2. End-to-end ChapterPlateEngine warm cache hit (zero file re-reads/re-hashes)
    eng = plates.ChapterPlateEngine(
        subdir="ch_test",
        real_root=real_root,
        target_size=(640, 360),
    )
    out1 = eng.render_plate_to_cache("sample.jpg")
    assert out1.is_file()

    # On warm cache hit, _source_fingerprint must not call hashlib.sha256 at all
    orig_fp = plates._source_fingerprint
    fp_hash_calls = 0

    def _spy_fp(src):
        nonlocal fp_hash_calls
        before = hash_calls
        res = orig_fp(src)
        fp_hash_calls += hash_calls - before
        return res

    with patch("components.plates.hashlib.sha256", side_effect=_counting_sha256), patch(
        "components.plates._source_fingerprint", side_effect=_spy_fp
    ):
        out2 = eng.render_plate_to_cache("sample.jpg")
        assert out2 == out1
        assert fp_hash_calls == 0

    # Modifying source bytes invalidates cache immediately
    Image.new("RGB", (640, 360), (160, 40, 60)).save(photo, quality=90)
    out3 = eng.render_plate_to_cache("sample.jpg")
    assert out3 != out1


def test_resolution_aware_plate_builds_and_no_cache_key_collisions(tmp_path, monkeypatch):
    """Draft 720p/1080p builds output exact target dimensions and never collide with 4K or each other."""
    real_root = tmp_path / "real"
    (real_root / "a").mkdir(parents=True)
    (real_root / "b").mkdir(parents=True)
    img_a = real_root / "a" / "hero.jpg"
    img_b = real_root / "b" / "hero.jpg"
    Image.new("RGB", (800, 450), (30, 60, 110)).save(img_a, quality=90)
    Image.new("RGB", (800, 450), (30, 60, 110)).save(img_b, quality=90)

    plates.clear_fingerprint_cache()
    eng = plates.ChapterPlateEngine(subdir="", real_root=real_root)

    p720 = eng.render_plate_to_cache("a/hero.jpg", target_size="720p")
    p1080 = eng.render_plate_to_cache("a/hero.jpg", target_size="1080p")
    p720_b = eng.render_plate_to_cache("b/hero.jpg", target_size="720p")

    assert p720 != p1080
    assert p720 != p720_b  # Same stem & same bytes in different subdirs must NOT collide

    with Image.open(p720) as im:
        assert im.size == (1280, 720)
    with Image.open(p1080) as im:
        assert im.size == (1920, 1080)

    # Environment variable override for draft renders
    monkeypatch.setenv("MANIM_PLATE_RESOLUTION", "720p")
    assert plates.resolve_plate_resolution() == (1280, 720)
    # Default plate_resolution_for_frame() remains 4K for backward compatibility
    assert plates.plate_resolution_for_frame() == (3840, 2160)

    # realmedia.render_glow_plate must include `blur` in its cache key
    monkeypatch.setattr(realmedia, "GRADED", tmp_path / "graded")
    g1 = realmedia.render_glow_plate(color=(240, 180, 41), alpha=110, size=256, blur=10)
    g2 = realmedia.render_glow_plate(color=(240, 180, 41), alpha=110, size=256, blur=40)
    assert g1 != g2
    assert g1.is_file() and g2.is_file()


# ---------------------------------------------------------------------------
# 5. Icon Loader Consolidation & SVG Sanitization
# ---------------------------------------------------------------------------


def test_svg_sanitization_strips_dangerous_markup_and_blocks_xxe():
    """sanitize_svg_markup strips scripts, event handlers, external hrefs, and blocks DTD/XXE."""
    malicious = (
        '<!DOCTYPE svg [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        'viewBox="0 0 24 24" onload="alert(1)">'
        "<script>alert('xss')</script>"
        "<foreignObject><body>bad</body></foreignObject>"
        '<a href="javascript:alert(1)"><path d="M2 2 L22 22" onclick="evil()" '
        'fill="url(https://evil.example/x.svg#p)" xlink:href="https://evil.example/e.png"/></a>'
        "</svg>"
    )
    with pytest.raises(ValueError, match="DTD|ENTITY"):
        icons.sanitize_svg_markup(malicious, reject_dtd=True)

    cleaned = icons.sanitize_svg_markup(malicious, reject_dtd=False)
    low = cleaned.lower()
    assert "<script" not in low
    assert "<foreignobject" not in low
    assert "onload" not in low
    assert "onclick" not in low
    assert "javascript:" not in low
    assert "https://evil.example" not in low
    assert "<!doctype" not in low
    assert "<!entity" not in low

    # layout.sanitize_svg_markup must delegate to the same canonical sanitizer
    assert layout.sanitize_svg_markup is icons.sanitize_svg_markup


def test_consolidated_icon_loader_sanitizes_and_enforces_containment(tmp_path):
    """load_sanitized_svg_mobject sanitizes SVGs and rejects path traversal."""
    bad_svg = tmp_path / "unsafe.svg"
    bad_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" onload="evil()">'
        "<script>alert(1)</script>"
        '<circle cx="12" cy="12" r="8" fill="#F0B429" onclick="boom()"/>'
        "</svg>",
        encoding="utf-8",
    )
    mob = icons.load_sanitized_svg_mobject(bad_svg, icons_root=tmp_path)
    assert isinstance(mob, m.SVGMobject)

    with pytest.raises(ValueError):
        icons.load_sanitized_svg_mobject(tmp_path / ".." / "escape.svg", icons_root=tmp_path)

    with pytest.raises(ValueError):
        badges.icon("../escape", C.GOLD)

    # Consolidated badges.deep_icon and safe_deep_icon work with WCAG secondary contrast
    di = badges.deep_icon("shield", color=C.GOLD, height=0.8, bg=C.BG)
    assert len(di.submobjects) >= 1
    sdi = badges.safe_deep_icon("shield", color=C.GOLD, height=0.8, bg=C.BG)
    assert sdi is not None


# ---------------------------------------------------------------------------
# 6. Permanent Owner Rules
# ---------------------------------------------------------------------------


def test_owner_rules_no_forbidden_google_spelling_in_components():
    """Always write كوكل (never غوغل) across components/."""
    comp_dir = Path(__file__).resolve().parent.parent / "components"
    offenders = []
    for py in sorted(comp_dir.glob("*.py")):
        text = py.read_text(encoding="utf-8")
        if "غوغل" in text:
            offenders.append(py.name)
    assert offenders == [], f"Forbidden spelling 'غوغل' found in: {offenders}"
