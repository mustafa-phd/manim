"""Wave 18C regression tests: bottom-15% caption zone, wide-group clamp_safe fix,
effective visual-height linting, WCAG <= -20 dB SFX presets, and RETENTION_BEATS runtime dispatch."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from manim import RIGHT, Rectangle, RoundedRectangle, Scene, Text, VGroup

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


# ---------------------------------------------------------------------------
# 1. Bottom-15% Closed-Caption Safe Zone & Wide-Group clamp_safe Fix
# ---------------------------------------------------------------------------


def test_layout_bottom_15_percent_caption_safe_constants_and_clamping():
    from components import layout

    assert layout.CAPTION_SAFE_RATIO == pytest.approx(0.15)
    assert layout.SAFE_X == pytest.approx(5.69, abs=0.01)
    assert layout.SAFE_Y == pytest.approx(3.20, abs=0.01)
    assert layout.SAFE_Y_TOP == pytest.approx(3.20, abs=0.01)
    # 15% of 8.0 height = 1.20 units above -4.0 -> -2.80
    assert layout.SAFE_Y_BOTTOM == pytest.approx(-2.80, abs=1e-6)

    # Element placed deep in bottom caption zone is lifted to y >= -2.80
    low_card = Rectangle(width=3.0, height=1.0).move_to([0.0, -3.4, 0.0])
    layout.clamp_safe(low_card)
    assert low_card.get_bottom()[1] >= layout.SAFE_Y_BOTTOM - 1e-5
    assert low_card.get_top()[1] <= layout.SAFE_Y_TOP + 1e-5

    # safe_clamp() also enforces the bottom-15% caption zone
    low_card2 = Rectangle(width=2.5, height=0.8).move_to([-6.5, -3.5, 0.0])
    layout.safe_clamp(low_card2)
    assert low_card2.get_left()[0] >= -layout.SAFE_X - 1e-5
    assert low_card2.get_bottom()[1] >= layout.SAFE_Y_BOTTOM - 1e-5


def test_clamp_safe_wide_group_at_38pt_floor_centers_without_left_edge_clipping():
    from components import layout
    from components.arabic import ar

    # Build 3 wide 38pt Arabic cards whose combined width (~12.25) exceeds 11.38 (2 * SAFE_X)
    cards = []
    for phrase in ("الخدمات", "التحول", "المنصة"):
        txt = ar(phrase, size=38)
        bg = RoundedRectangle(
            width=max(3.85, float(txt.width) + 0.35),
            height=1.2,
            corner_radius=0.14,
            fill_opacity=0.9,
        )
        txt.move_to(bg.get_center())
        cards.append(VGroup(bg, txt))

    wide_row = VGroup(*cards).arrange(RIGHT, buff=0.35)
    # Shift rightward to reproduce the old bug where pinning right edge pushed left card off-screen
    wide_row.shift([1.4, 0.0, 0.0])
    assert 2.0 * layout.SAFE_X < wide_row.width < 14.22

    layout.clamp_safe(wide_row)

    # 38pt mobile typography floor must be preserved
    eff = layout.effective_font_size(wide_row)
    assert eff is not None and eff >= 38.0 - 1e-6

    # Must center symmetrically at x=0 rather than pinning right edge at +5.69 and shoving left card off-screen
    assert wide_row.get_center()[0] == pytest.approx(0.0, abs=1e-4)
    assert abs(float(wide_row.get_left()[0]) + float(wide_row.get_right()[0])) < 1e-4
    assert float(wide_row.get_left()[0]) > -7.11 + 0.25

    # Wide group with headroom above 38pt (68pt) should shrink cleanly inside [-SAFE_X, +SAFE_X]
    large_cards = [ar("الخدمات الرقمية", size=68), ar("المنصة الموحدة", size=68)]
    large_row = VGroup(*large_cards).arrange(RIGHT, buff=0.4)
    assert large_row.width > 2.0 * layout.SAFE_X
    layout.clamp_safe(large_row)
    assert large_row.width <= 2.0 * layout.SAFE_X + 1e-3
    assert large_row.get_left()[0] >= -layout.SAFE_X - 1e-3
    assert large_row.get_right()[0] <= layout.SAFE_X + 1e-3
    assert layout.effective_font_size(large_row) >= 38.0 - 1e-6


# ---------------------------------------------------------------------------
# 2. lint_frame() Bottom-15% Caption-Zone & Post-Scale Visual Height Gate
# ---------------------------------------------------------------------------


def test_lint_frame_detects_bottom_15_percent_text_and_card_collisions():
    from components import sync
    from components.arabic import ar
    from components.tokens import C

    assert sync.CAPTION_ZONE_Y_16_9 == pytest.approx(-2.80, abs=1e-6)

    class _DummyScene(sync.SyncedChapterScene):
        def construct(self):
            pass

    # Text intruding at y = -2.84 (inside bottom 15%, would have missed old -2.85 threshold)
    sc_txt = _DummyScene()
    low_txt = ar("نص داخل منطقة الترجمة", size=40, color=C.TEXT)
    low_txt.move_to([0.0, -2.84 + float(low_txt.height) / 2.0, 0.0])
    sc_txt.add(low_txt)

    issues = sc_txt.lint_frame(require_logo=False, strict=False)
    cap_issues = [v for v in issues if v["kind"] == "caption_zone_collision"]
    assert cap_issues, f"Expected caption_zone_collision for text at y=-2.84, got {issues}"
    assert cap_issues[0].get("wcag") == "WCAG 2.2 SC 1.2.2"
    assert cap_issues[0].get("caption_zone_y") == pytest.approx(-2.80, abs=1e-3)

    # Default structural lint raises LayoutLintError on caption_zone_collision
    with pytest.raises(sync.LayoutLintError):
        sc_txt.lint_frame(require_logo=False)

    # Foreground card (without text) intruding below -2.80 is also caught automatically
    sc_card = _DummyScene()
    low_card = RoundedRectangle(
        width=4.0,
        height=1.0,
        corner_radius=0.12,
        fill_color=C.SURFACE,
        fill_opacity=0.92,
        stroke_color=C.GOLD,
    )
    low_card.move_to([0.0, -2.55, 0.0])  # bottom = -3.05 < -2.80
    sc_card.add(low_card)

    card_issues = sc_card.lint_frame(require_logo=False, strict=False)
    card_cap = [v for v in card_issues if v["kind"] == "caption_zone_collision"]
    assert card_cap, f"Expected caption_zone_collision for foreground card below -2.80, got {card_issues}"
    assert card_cap[0].get("wcag") == "WCAG 2.2 SC 1.2.2"

    # Caption-exempt card is allowed
    low_card.is_caption = True
    exempt_issues = sc_card.lint_frame(require_logo=False, strict=False)
    assert not [v for v in exempt_issues if v["kind"] == "caption_zone_collision"]


def test_lint_frame_flags_scaled_down_arabic_text_and_visual_height():
    from components import sync
    from components.arabic import ar
    from components.tokens import C

    class _DummyScene(sync.SyncedChapterScene):
        def construct(self):
            pass

    # 1. ar() text scaled down directly below 38pt floor
    sc1 = _DummyScene()
    shrunk = ar("نص عربي مصغر بشكل غير مقروء", size=44, color=C.TEXT)
    shrunk.scale(0.55)
    sc1.add(shrunk)
    v1 = sc1.lint_frame(require_logo=False, strict=False)
    assert any(v["kind"] == "font_too_small" for v in v1), f"Expected font_too_small, got {v1}"

    # 2. Text mobject with stale _effective_font_size=48 and no _orig_height but tiny visual height
    sc2 = _DummyScene()
    raw_txt = Text("العراق الرقمي", font=sync.CANONICAL_FONT, font_size=48, color=C.TEXT)
    raw_txt.scale(0.30)
    raw_txt._effective_font_size = 48.0  # stale metadata attempting to mask tiny height
    raw_txt._orig_height = None
    raw_txt._orig_width = None
    # Override font_size property via a small proxy attribute check: visual height < MIN_TEXT_VISUAL_HEIGHT
    assert raw_txt.height < sync.MIN_TEXT_VISUAL_HEIGHT
    sc2.add(raw_txt)
    v2 = sc2.lint_frame(require_logo=False, strict=False)
    assert any(v["kind"] == "font_too_small" for v in v2), f"Expected visual-height font_too_small, got {v2}"

    # 3. Legible 38pt Arabic text passes without font_too_small
    sc3 = _DummyScene()
    ok_txt = ar("بيانات واضحة", size=38, color=C.TEXT)
    sc3.add(ok_txt)
    v3 = sc3.lint_frame(require_logo=False, strict=False)
    assert not [v for v in v3 if v["kind"] == "font_too_small"], f"Unexpected font_too_small: {v3}"


# ---------------------------------------------------------------------------
# 3. WCAG 2.2 SC 1.4.7 SFX Preset Clamp (All 12 <= -20.0 dB)
# ---------------------------------------------------------------------------


def test_all_12_sfx_presets_clamped_to_wcag_minus_20_db():
    from components import sync

    assert sync.SFX_MAX_GAIN_DB <= -20.0
    assert len(sync.SFX_PRESETS) == 12
    for name, cfg in sync.SFX_PRESETS.items():
        gain = float(cfg["gain_db"])
        assert gain <= -20.0, (
            f"SFX preset {name!r} gain_db={gain} exceeds WCAG 2.2 SC 1.4.7 ceiling (-20.0 dB)"
        )


# ---------------------------------------------------------------------------
# 4. RETENTION_BEATS Runtime Dispatch & Deterministic Global/Local Timestamps
# ---------------------------------------------------------------------------


def test_retention_beats_runtime_dispatch_dedup_and_timestamp_metadata(tmp_path):
    from components import sync
    from pipeline import audio_master

    class _NoOpShot(Scene):
        def construct(self):
            pass

    class _RetentionChapter(sync.SyncedChapterScene):
        chapter_id = "ch02"
        t0 = 45.0
        lint_enabled = False
        SHOTS = (_NoOpShot,)
        RETENTION_BEATS = (
            ("rehook.ch02_zero_cash", "ch02.rehook_zero_cash", "rehook_2m30_3m00"),
            ("turn.ch02_riser", "ch02.turn_riser", "trough_turn_1"),
            ("drop.ch02_impact", "ch02.drop_impact", "trough_turn_3"),
        )

    sc = _RetentionChapter()
    sc.cue_times = {
        "rehook.ch02_zero_cash": 6.5,
        "turn.ch02_riser": 14.0,
        "drop.ch02_impact": 22.0,
    }
    # Pre-schedule one beat via cue_chapter_sfx-style call to verify zero duplication
    sc.cue_sound("stinger", label="ch02.rehook_zero_cash", at=6.5)

    sc.run_chapter_shots(sc.SHOTS)

    # All 3 retention beats should be tracked and emitted with zero duplicates
    assert len(sc._dispatched_retention_beats) == 3
    by_label = {}
    for ev in sc._sfx_events:
        lbl = ev.get("label")
        assert lbl not in by_label, f"Duplicate SFX event emitted for {lbl!r}"
        by_label[lbl] = ev

    assert set(by_label.keys()) == {
        "ch02.rehook_zero_cash",
        "ch02.turn_riser",
        "ch02.drop_impact",
    }
    # Existing event preserved & enriched with beat_kind/cue_key
    assert by_label["ch02.rehook_zero_cash"]["beat_kind"] == "rehook_2m30_3m00"
    assert by_label["ch02.rehook_zero_cash"]["cue_key"] == "rehook.ch02_zero_cash"
    # Newly dispatched beats map to riser & sub_drop with WCAG <= -20 dB gain
    assert by_label["ch02.turn_riser"]["preset"] == "riser"
    assert by_label["ch02.turn_riser"]["t"] == pytest.approx(14.0)
    assert by_label["ch02.turn_riser"]["gain_db"] <= -20.0
    assert by_label["ch02.drop_impact"]["preset"] == "sub_drop"
    assert by_label["ch02.drop_impact"]["t"] == pytest.approx(22.0)
    assert by_label["ch02.drop_impact"]["gain_db"] <= -20.0

    # Export chapter timeline and verify deterministic local/global metadata prevents double-offset desync
    ch2_json = tmp_path / "sfx-ch02.timeline.json"
    payload, _ = sc.export_sfx_timeline(out_path=ch2_json)
    loaded = json.loads(ch2_json.read_text(encoding="utf-8"))
    assert loaded["t0"] == pytest.approx(45.0)
    assert loaded["timestamp_mode"] == "local"
    assert loaded["global_timestamps"] is False
    assert len(loaded["retention_beats"]) == 3
    for ev in loaded["sounds"]:
        assert ev["is_global"] is False
        assert ev["timestamp_mode"] == "local"
        assert ev["global_t"] == pytest.approx(45.0 + ev["t"], abs=1e-4)
        assert "local_t" not in ev

    # Merge ch01 (dur=45.5s, xfade=0.5s -> ch02 offset=45.0s) + ch02 timeline: zero double-offset!
    ch1_json = tmp_path / "sfx-ch01.timeline.json"
    ch1 = sync.SyncedChapterScene()
    ch1.chapter_id = "ch01"
    ch1.cue_sound("stinger", label="ch01.opening", at=4.0)
    ch1.export_sfx_timeline(out_path=ch1_json)

    merged, _ = audio_master.merge_chapter_sfx_timelines(
        [
            {"chapter_id": "ch01", "duration": 45.5, "timeline_path": ch1_json},
            {"chapter_id": "ch02", "duration": 30.0, "timeline_path": ch2_json},
        ],
        xfade_dur=0.5,
        out_path=tmp_path / "sfx.timeline.json",
        ensure_assets=False,
    )
    merged_by_label = {ev["label"]: ev for ev in merged["sounds"] if "label" in ev}
    assert merged_by_label["ch01.opening"]["t"] == pytest.approx(4.0, abs=1e-3)
    assert merged_by_label["ch02.rehook_zero_cash"]["t"] == pytest.approx(51.5, abs=1e-3)
    assert merged_by_label["ch02.turn_riser"]["t"] == pytest.approx(59.0, abs=1e-3)
    assert merged_by_label["ch02.drop_impact"]["t"] == pytest.approx(67.0, abs=1e-3)

    # Also test global-timestamp chapter timeline (is_global=True): merge must NOT double-offset!
    ch2_global = sync.SyncedChapterScene()
    ch2_global.chapter_id = "ch02"
    ch2_global.t0 = 45.0
    ch2_global.cue_sound("tension_riser", label="ch02.global_riser", at=55.0)
    ch2_global_json = tmp_path / "sfx-ch02-global.timeline.json"
    ch2_global.export_sfx_timeline(out_path=ch2_global_json)
    g_loaded = json.loads(ch2_global_json.read_text(encoding="utf-8"))
    assert g_loaded["timestamp_mode"] == "global"
    assert g_loaded["global_timestamps"] is True
    assert g_loaded["sounds"][0]["local_t"] == pytest.approx(10.0)

    merged_g, _ = audio_master.merge_chapter_sfx_timelines(
        [
            {"chapter_id": "ch01", "duration": 45.5, "timeline_path": ch1_json},
            {"chapter_id": "ch02", "duration": 30.0, "timeline_path": ch2_global_json},
        ],
        xfade_dur=0.5,
        out_path=tmp_path / "sfx-global.timeline.json",
        ensure_assets=False,
    )
    merged_g_by_label = {ev["label"]: ev for ev in merged_g["sounds"] if "label" in ev}
    assert merged_g_by_label["ch02.global_riser"]["t"] == pytest.approx(55.0, abs=1e-3)
    assert merged_g_by_label["ch02.global_riser"]["local_t"] == pytest.approx(10.0, abs=1e-3)
