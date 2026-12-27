"""Comprehensive test suite for Wave 5C: Seamless Loopable 9:16 3D Shorts & 5-Short Catalog.

Covers:
1. Complete 5-Short `SHORTS_CATALOG` registration, metadata (25-45s targets, Arabic hooks,
   loop-bridge phrases, long-form CTA targets, declared 3D components), and `IraqTrillionShortScene`
   backward compatibility.
2. Canonical `VerticalShortScene.loop_bridge()` contract: visual continuity back to Frame-1 hook
   coordinates, audio continuity cues (`loop_bridge_riser` + `loop_seamless_return`), rejection of
   premature end-signals & banned disclaimers, and `require_loop_bridge=True` validation.
3. Strict `<= 4.0s` static-hold ceiling enforcement on `VerticalShortScene.wait()` and kinetic
   sub-beat pacing in `sync_to_beat_end()`.
4. Full headless runtime `construct()` validation across all 5 native 9:16 3D Short scenes:
   - Native 3D primitives from `components/three_d.py` inside `ThreeDScene`
   - Full platform safe zones (`>= 35%` bottom, `>= 18%` right)
   - Full-color `brand/logo_nobg.png` (`ImageMobject`, never `SVGMobject`)
   - Strict `Noto Kufi Arabic` (`>= 42pt` post-scaling effective font size) & WCAG 2.2 AA contrast
   - Zero premature end-signals and zero banned disclaimers
5. Reusable card/3D/loop-bridge primitives in `videos/iraq-digital-govt/shorts/cards.py` (`load_short_kufi_pil_font`,
   `vertical_3d_orbital_network`, `vertical_3d_tower_stack`, `vertical_loop_bridge_card`) and
   PEP 585/604 typing cleanliness.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest
from manim import ImageMobject, MarkupText, SVGMobject, ThreeDScene

from shorts.cards import (
    AR_FONT,
    load_short_kufi_pil_font,
    measure_effective_font_size,
    vertical_3d_orbital_network,
    vertical_3d_tower_stack,
    vertical_caption_bar,
    vertical_hook_card,
    vertical_loop_bridge_card,
)
from shorts.scene import (
    DEFAULT_RETENTION_BEATS,
    IraqTrillionShortScene,
    LOGO_PNG_PATH,
    MAX_STATIC_HOLD_SECONDS,
    PREMATURE_END_SIGNALS,
    SHORTS_CATALOG,
    Short02CloudIraqScene,
    Short03OilVsTechScene,
    Short04Article19Scene,
    Short05FutureDecisionScene,
    ShortCatalogEntry,
    VerticalShortScene,
    find_banned_disclaimers,
    find_premature_end_signals,
    get_short_scene,
)
from shorts.theme import (
    BOTTOM_EXCLUSION_RATIO,
    MIN_ARABIC_FONT_SIZE,
    PLATFORM_UI_EXCLUSION_Y,
    RIGHT_EXCLUSION_RATIO,
    SAFE_CENTER_X,
    SAFE_X_MAX,
    SAFE_X_MIN,
    configure_vertical_preview,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
_ARABIC_RE = re.compile(r"[\u0600-\u06FF]")

# Construct banned disclaimer via Unicode escapes so literal words never appear in source.
_BANNED_DISCLAIMER_SAMPLE = (
    "\u0631\u0633\u0645 \u062a\u0648\u0636\u064a\u062d\u064a - "
    "\u0628\u0633 \u0645\u0648 \u0628\u0645\u0642\u0627\u0633"
)

EXPECTED_SCENE_CLASSES = (
    IraqTrillionShortScene,
    Short02CloudIraqScene,
    Short03OilVsTechScene,
    Short04Article19Scene,
    Short05FutureDecisionScene,
)


def _run_scene_headless_construct(
    scene_cls: type[VerticalShortScene],
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[VerticalShortScene, list[tuple[str, float]]]:
    """Instantiate `scene_cls`, fast-mock Manim's low-level renderer clock while preserving
    `VerticalShortScene.wait()` / `play()` guards, and execute `construct()` end-to-end."""
    configure_vertical_preview(540, 960, 30)
    scene = scene_cls()
    scene.setup()

    clock = {"t": 0.0}
    timeline_events: list[tuple[str, float]] = []

    def fake_super_play(self_sc, *anims, **kwargs):
        rt = float(kwargs.get("run_time", 1.0))
        timeline_events.append(("play", rt))
        clock["t"] += rt

    def fake_super_wait(self_sc, duration=1.0, *args, **kwargs):
        dur = float(duration)
        timeline_events.append(("wait", dur))
        clock["t"] += dur

    monkeypatch.setattr(ThreeDScene, "play", fake_super_play)
    monkeypatch.setattr(ThreeDScene, "wait", fake_super_wait)
    monkeypatch.setattr(type(scene), "time", property(lambda _s: clock["t"]))

    scene.construct()
    return scene, timeline_events


# ---------------------------------------------------------------------------
# 1. Complete 5-Short Catalog & IraqTrillionShortScene Backward Compatibility
# ---------------------------------------------------------------------------
def test_shorts_catalog_has_all_five_scenes_and_valid_metadata():
    assert len(SHORTS_CATALOG) == 5
    entries = list(SHORTS_CATALOG.values())
    assert [e.order for e in entries] == [1, 2, 3, 4, 5]
    assert tuple(e.scene_cls for e in entries) == EXPECTED_SCENE_CLASSES

    # Backward compatibility: IraqTrillionShortScene is Short 1 with 25s default cadence
    assert entries[0].scene_cls is IraqTrillionShortScene
    assert DEFAULT_RETENTION_BEATS[-1].end_s == 25.0
    assert get_short_scene("IraqTrillionShortScene") is IraqTrillionShortScene
    assert get_short_scene("short01") is IraqTrillionShortScene
    assert get_short_scene("short01_cash_vs_tech") is IraqTrillionShortScene

    for slug, entry in SHORTS_CATALOG.items():
        assert isinstance(entry, ShortCatalogEntry)
        assert entry.slug == slug
        assert issubclass(entry.scene_cls, VerticalShortScene)
        assert issubclass(entry.scene_cls, ThreeDScene)
        assert 25.0 <= entry.duration_target_s <= 45.0
        assert entry.scene_cls.retention_beats[-1].end_s == pytest.approx(entry.duration_target_s)

        # Non-empty Arabic hook, loop-bridge phrase, and long-form CTA metadata
        assert entry.hook_text.strip() and _ARABIC_RE.search(entry.hook_text)
        assert entry.loop_bridge_phrase.strip() and _ARABIC_RE.search(entry.loop_bridge_phrase)
        assert entry.long_form_cta_target.strip()
        assert entry.long_form_cta_label.strip() and _ARABIC_RE.search(entry.long_form_cta_label)
        assert len(entry.three_d_components) >= 2

        # Zero premature end-signals or banned disclaimers anywhere in metadata
        for text_val in (
            entry.title_ar,
            entry.hook_text,
            entry.loop_bridge_phrase,
            entry.long_form_cta_label,
            *(b.cue_text for b in entry.scene_cls.retention_beats),
        ):
            assert find_premature_end_signals(text_val) == [], f"End-signal in {slug}: {text_val!r}"
            assert find_banned_disclaimers(text_val) == [], f"Banned disclaimer in {slug}: {text_val!r}"

        # Lookup by slug, short_id, and class name all resolve cleanly
        assert get_short_scene(entry.slug) is entry.scene_cls
        assert get_short_scene(entry.short_id) is entry.scene_cls
        assert get_short_scene(entry.scene_cls.__name__) is entry.scene_cls

        as_dict = entry.to_dict()
        assert as_dict["scene_class"] == entry.scene_cls.__name__
        assert as_dict["duration_target_s"] == entry.duration_target_s

    with pytest.raises(KeyError):
        get_short_scene("nonexistent_short_slug")


# ---------------------------------------------------------------------------
# 2. Seamless `loop_bridge()` Contract & Premature End-Signal Guards
# ---------------------------------------------------------------------------
def test_loop_bridge_visual_audio_continuity_and_premature_end_signal_rejection(monkeypatch):
    configure_vertical_preview(540, 960, 30)
    scene = VerticalShortScene()
    scene.setup()
    monkeypatch.setattr(ThreeDScene, "play", lambda self_sc, *a, **kw: None)
    monkeypatch.setattr(ThreeDScene, "wait", lambda self_sc, *a, **kw: None)

    hook = vertical_hook_card("تطبيقات التوصيل تصير أغلى؟", "حسبناها بالأرقام الرسمية")
    scene.place_hero(hook, y_center=2.25)
    frame1_center = [round(float(c), 3) for c in hook.get_center()]
    cap1 = vertical_caption_bar("هل ضرائب التطبيقات تزيد كلفة جيبك؟")
    scene.register_frame1_hook(
        hook,
        cap1,
        y_center=2.25,
        hook_factory=lambda: vertical_hook_card("تطبيقات التوصيل تصير أغلى؟", "حسبناها بالأرقام الرسمية"),
        caption_text="تطبيقات التوصيل تصير أغلى؟",
    )

    # Without calling loop_bridge(), require_loop_bridge=True must fail
    pre_report = scene.validate_vertical_layout(require_loop_bridge=True)
    assert not pre_report["ok"]
    assert any("loop_bridge" in err for err in pre_report["errors"])

    # Premature end-signals MUST be rejected by loop_bridge()
    for bad_signal in ("شكرا للمشاهدة", "اشترك بالقناة", "لا تنسى اللايك", "انتهى الفيديو"):
        with pytest.raises(ValueError, match="Premature end-signal"):
            scene.loop_bridge(closing_mob=hook, bridge_phrase=bad_signal)

    # Banned illustration disclaimer MUST be rejected by loop_bridge()
    with pytest.raises(ValueError, match="Banned disclaimer"):
        scene.loop_bridge(closing_mob=hook, bridge_phrase=_BANNED_DISCLAIMER_SAMPLE)

    # Valid loop_bridge() returns cleanly to Frame-1 hook coordinates & emits audio cues
    closing = vertical_loop_bridge_card(
        bridge_phrase="وهذا يرجّعنا لأول سؤال",
        hook_echo="تطبيقات التوصيل تصير أغلى؟",
    )
    scene.place_hero(closing, y_center=2.25)
    record = scene.loop_bridge(
        closing_mob=closing,
        bridge_phrase="وهذا يرجّعنا لأول سؤال عن جيبك",
        long_form_cta="شاهد الحساب الكامل في الفيديو المرتبط",
        run_time=1.0,
    )
    assert record["invoked"] is True
    assert record["visual_target_matched"] is True
    assert record["frame1_center"][0] == pytest.approx(frame1_center[0], abs=0.05)
    assert record["frame1_center"][1] == pytest.approx(frame1_center[1], abs=0.05)
    cue_types = [ev["type"] for ev in record["audio_cues"]]
    assert cue_types == ["loop_bridge_riser", "loop_seamless_return"]
    assert scene.loop_bridge_invoked is True

    post_report = scene.validate_vertical_layout(require_loop_bridge=True)
    assert post_report["ok"], f"Post-loop_bridge layout failed: {post_report['errors']}"
    assert post_report["loop_bridge_invoked"] is True
    assert post_report["premature_end_signals"] == []


# ---------------------------------------------------------------------------
# 3. Strict <= 4.0s Static-Hold Ceiling Enforcement
# ---------------------------------------------------------------------------
def test_static_hold_ceiling_enforced_in_wait_and_sync_to_beat_end(monkeypatch):
    assert MAX_STATIC_HOLD_SECONDS == 4.0
    configure_vertical_preview(540, 960, 30)
    scene = VerticalShortScene()
    scene.setup()

    clock = {"t": 10.0}
    monkeypatch.setattr(ThreeDScene, "play", lambda self_sc, *a, **kw: clock.__setitem__("t", clock["t"] + float(kw.get("run_time", 1.0))))
    monkeypatch.setattr(ThreeDScene, "wait", lambda self_sc, dur=1.0, *a, **kw: clock.__setitem__("t", clock["t"] + float(dur)))
    monkeypatch.setattr(type(scene), "time", property(lambda _s: clock["t"]))

    # Direct wait > 4.0s must raise ValueError
    with pytest.raises(ValueError, match="4.0s"):
        scene.wait(4.5)

    # sync_to_beat_end across 10s PAYOFF_10_20S beat (10.0 -> 20.0) must chunk with kinetic pulses
    hook = vertical_hook_card("سؤال سريع؟", "بالأرقام الرسمية")
    scene.place_hero(hook, y_center=2.25)
    scene.sync_to_beat_end("PAYOFF_10_20S", pulse_mobject=hook)

    assert clock["t"] == pytest.approx(20.0, abs=0.1)
    assert scene._static_holds
    assert max(scene._static_holds) <= MAX_STATIC_HOLD_SECONDS
    assert any(ev["kind"] == "play" for ev in scene._pacing_events)


# ---------------------------------------------------------------------------
# 4. Headless Runtime `construct()` Validation Across All 5 Native 9:16 3D Shorts
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("slug", list(SHORTS_CATALOG.keys()))
def test_all_five_shorts_headless_construct_3d_loop_safe_zones_and_pacing(slug, monkeypatch):
    entry = SHORTS_CATALOG[slug]
    scene, timeline_events = _run_scene_headless_construct(entry.scene_cls, monkeypatch)

    # 1. Native 9:16 safe zones (>= 35% bottom, >= 18% right)
    assert BOTTOM_EXCLUSION_RATIO >= 0.35
    assert RIGHT_EXCLUSION_RATIO >= 0.18

    # 2. Full-color PNG logo (ImageMobject, never SVGMobject)
    assert LOGO_PNG_PATH.is_file()
    assert isinstance(scene.channel_logo, ImageMobject)
    assert not isinstance(scene.channel_logo, SVGMobject)
    assert scene.channel_logo.logo_source_path.suffix.lower() == ".png"

    # 3. Seamless loop_bridge() invoked with visual & audio continuity
    assert scene.loop_bridge_invoked is True
    lb = scene.get_loop_bridge_record()
    assert lb is not None
    assert lb["invoked"] is True
    assert lb["visual_target_matched"] is True
    assert [ev["type"] for ev in lb["audio_cues"]] == ["loop_bridge_riser", "loop_seamless_return"]
    assert abs(lb["frame1_center"][0] - SAFE_CENTER_X) <= 0.10

    # 4. Strict <= 4.0s static-hold ceiling across entire Short timeline
    waits = [dur for kind, dur in timeline_events if kind == "wait"]
    plays = [dur for kind, dur in timeline_events if kind == "play"]
    assert plays, f"{slug} emitted zero play() animations"
    assert all(w <= MAX_STATIC_HOLD_SECONDS + 1e-6 for w in waits), (
        f"{slug} exceeded 4.0s static hold: {waits}"
    )
    total_s = sum(dur for _, dur in timeline_events)
    assert total_s >= entry.duration_target_s - 0.15

    # 5. Full layout, 3D geometry, Noto Kufi Arabic, >=42pt, WCAG AA, & zero end-signal audit
    report = scene.validate_vertical_layout(require_loop_bridge=True)
    assert report["ok"], f"{slug} layout validation failed: {report['errors']}"
    assert report["has_three_d"] is True
    assert report["min_effective_font_size"] >= MIN_ARABIC_FONT_SIZE - 0.05
    assert report["caption_bright_frame_contrast"] >= 4.5
    assert report["max_static_hold_s"] <= MAX_STATIC_HOLD_SECONDS
    assert report["premature_end_signals"] == []
    assert report["loop_bridge_invoked"] is True

    # 6. Captions export cleanly with zero premature end-signals
    vtt = scene.export_captions_vtt(language="ar")
    assert vtt.startswith("WEBVTT\n")
    for sig in PREMATURE_END_SIGNALS:
        assert sig not in vtt, f"Premature end-signal {sig!r} leaked into VTT of {slug}"


# ---------------------------------------------------------------------------
# 5. Reusable 3D / Loop-Bridge / PIL Font Primitives & PEP 585/604 Cleanliness
# ---------------------------------------------------------------------------
def test_reusable_cards_3d_primitives_and_strict_kufi_pil_font():
    # Canonical PIL Noto Kufi loader enforces >= 42pt and strict Noto Kufi Arabic
    pil_font = load_short_kufi_pil_font(48)
    assert pil_font.getname()[0] == AR_FONT
    with pytest.raises(ValueError, match="42"):
        load_short_kufi_pil_font(32)

    configure_vertical_preview(540, 960, 30)
    scene = VerticalShortScene()
    scene.setup()

    orbital = vertical_3d_orbital_network(
        title="خريطة بيانات العراق",
        center_label="العراق",
        node_labels=["محلي", "خارجي", "حماية"],
        caption="توطين البيانات داخل البلد",
    )
    assert orbital.is_three_d is True
    assert orbital.three_d_source == "components.three_d.orbital_network_3d"

    tower = vertical_3d_tower_stack(
        title="الضوابط المؤسسية",
        tower_label="القانون فوق القرار",
        floors=4,
        caption="الحكم بالنتيجة لا بالاسم",
    )
    assert tower.is_three_d is True
    assert tower.three_d_source == "components.three_d.building_tower_3d"

    loop_card = vertical_loop_bridge_card(
        bridge_phrase="وهذا يرجّعنا لأول سؤال",
        hook_echo="تطبيقات التوصيل تصير أغلى؟",
    )
    assert getattr(loop_card, "is_loop_bridge", False) is True

    cap = vertical_caption_bar("اختبار البطاقات ثلاثية الأبعاد")
    for card in (orbital, tower, loop_card):
        scene.clear_stage()
        scene.place_hero(card, y_center=2.25)
        scene.set_caption(cap)
        scene.add(card)
        rep = scene.validate_vertical_layout(content_mobjects=[card], caption_mobject=cap)
        assert rep["ok"], f"Card {card} failed layout validation: {rep['errors']}"
        assert rep["min_effective_font_size"] >= MIN_ARABIC_FONT_SIZE - 0.05
        assert card.get_left()[0] >= SAFE_X_MIN - 0.05
        assert card.get_right()[0] <= SAFE_X_MAX + 0.05
        assert card.get_bottom()[1] >= PLATFORM_UI_EXCLUSION_Y

        for mob in card.get_family():
            if isinstance(mob, MarkupText):
                assert mob.font == AR_FONT
                eff = measure_effective_font_size(mob)
                assert eff is not None and eff >= MIN_ARABIC_FONT_SIZE - 0.05


def test_pep585_604_typing_and_zero_banned_disclaimers_in_wave5c_files():
    legacy_typing_names = {"List", "Dict", "Tuple", "Set", "Optional", "Union", "Callable"}
    targets = (
        REPO_ROOT / "videos" / "iraq-digital-govt" / "shorts" / "scene.py",
        REPO_ROOT / "videos" / "iraq-digital-govt" / "shorts" / "cards.py",
        REPO_ROOT / "tests" / "test_shorts_loop_and_catalog.py",
    )
    for path in targets:
        src = path.read_text(encoding="utf-8")
        assert find_banned_disclaimers(src) == [], f"Banned disclaimer found in {path}"
        tree = ast.parse(src, filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == "typing":
                imported = {alias.name for alias in node.names}
                overlap = imported & legacy_typing_names
                assert not overlap, f"Legacy typing imports {overlap} in {path}; use PEP 585/604."
