"""3-5-10-20s vertical Shorts `ThreeDScene` base class (`VerticalShortScene`) and concrete Short scene.

Enforces:
- Native 9:16 vertical aspect ratio (2160x3840 @ 60fps master; zero horizontal cropping/black bars).
- Full platform UI safe zones (>= 35% bottom exclusion, >= 17.8% right exclusion, safe top/left).
- Full-color top-left channel logo via `components/layout.py`'s PNG pipeline (`brand/logo_nobg.png`
  loaded as `ImageMobject` — never solid-black raw `SVGMobject`), pinned via `add_fixed_in_frame_mobjects`.
- True-3D visual components powered by `components/three_d.py` inside `ThreeDScene`, while 2D HUD
  elements (backdrop, logo, captions) stay crisp and fixed in frame.
- Full 25s 3-5-10-20s retention cadence (`HOOK_0_3S`, `PROMISE_3_5S`, `ESCALATE_5_10S`,
  `PAYOFF_10_20S`, `BRIDGE_OUTRO`) with optional word-cue timing, SFX timeline hooks, and
  RTL BiDi / WebVTT / SRT caption export.
- Built-in relational safe-bounds / collision / contrast / bright-frame caption / post-scaling
  effective font-size (>= 42pt) validator (`validate_vertical_layout()`).
"""
from __future__ import annotations

import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Optional

_SHORTS_DIR = str(Path(__file__).resolve().parent)
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
while _SHORTS_DIR in sys.path:
    sys.path.remove(_SHORTS_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from manim import (
    DOWN,
    UP,
    Circle,
    ImageMobject,
    Line,
    MarkupText,
    Mobject,
    SVGMobject,
    Text,
    ThreeDScene,
    VGroup,
    config,
)

from components.layout import LOGO_BUNDLED_PNG, _rasterize_logo_png
from shorts.captions import (
    CaptionCue,
    DEFAULT_CAPTION_STYLE,
    ShortsCaptionStyle,
    export_srt,
    export_webvtt,
    verify_caption_bright_frame_contrast,
)
from shorts.cards import (
    AR_FONT,
    measure_effective_font_size,
    short_pop_in,
    short_write_rtl,
    vertical_3d_bar_chart,
    vertical_3d_metric_gauge,
    vertical_bridge_cta_card,
    vertical_caption_bar,
    vertical_comparison_card,
    vertical_hook_card,
)
from shorts.theme import (
    BLUE,
    CAPTION_Y_MAX,
    CAPTION_Y_MIN,
    CONTENT_WIDTH,
    DARK_INDIGO,
    FRAME_HEIGHT,
    FRAME_WIDTH,
    GOLD,
    GREEN,
    HERO_CENTER_Y,
    HERO_Y_MAX,
    HERO_Y_MIN,
    INDIGO,
    LOGO_ANCHOR_X,
    LOGO_ANCHOR_Y,
    LOGO_MAX_WIDTH,
    MIN_ARABIC_FONT_SIZE,
    PLATFORM_UI_EXCLUSION_Y,
    SAFE_CENTER_X,
    SAFE_X_MAX,
    SAFE_X_MIN,
    TOP_MARGIN_Y,
    VERTICAL_ASPECT_RATIO,
    contrast_ratio,
    wcag_ok,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
LOGO_SVG_PATH = REPO_ROOT / "brand" / "logo_nobg.svg"
LOGO_PNG_PATH = LOGO_BUNDLED_PNG

_ARABIC_CHAR_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]")


@dataclass(frozen=True)
class RetentionBeat:
    """Structured retention cue beat for the 3-5-10-20s Shorts cadence."""

    beat_id: str
    start_s: float
    end_s: float
    purpose: str
    cue_text: str = ""

    @property
    def duration_s(self) -> float:
        return round(self.end_s - self.start_s, 3)

    def to_dict(self) -> dict:
        data = asdict(self)
        data["duration_s"] = self.duration_s
        return data


DEFAULT_RETENTION_BEATS: tuple[RetentionBeat, ...] = (
    RetentionBeat(
        beat_id="HOOK_0_3S",
        start_s=0.0,
        end_s=3.0,
        purpose="First-second pocket/transaction hook question with gold hero focal point.",
        cue_text="تطبيقات التوصيل تصير أغلى؟",
    ),
    RetentionBeat(
        beat_id="PROMISE_3_5S",
        start_s=3.0,
        end_s=5.0,
        purpose="Clear promise to verify the claim using official published figures.",
        cue_text="حسبناها بالأرقام الرسمية",
    ),
    RetentionBeat(
        beat_id="ESCALATE_5_10S",
        start_s=5.0,
        end_s=10.0,
        purpose="Escalate with the 94% cash-outside-banks reality from Central Bank data.",
        cue_text="94% كاش خارج المصارف",
    ),
    RetentionBeat(
        beat_id="PAYOFF_10_20S",
        start_s=10.0,
        end_s=20.0,
        purpose="Payoff comparing 5.5B e-commerce sales against the 82.5M tax ceiling.",
        cue_text="5.5 مليار مقابل 82.5 مليون",
    ),
    RetentionBeat(
        beat_id="BRIDGE_OUTRO",
        start_s=20.0,
        end_s=25.0,
        purpose="Bridge directly to the full long-form video with zero generic end signal.",
        cue_text="الحساب الكامل بالفيديو",
    ),
)


def _bbox(mob: Mobject) -> tuple[float, float, float, float]:
    """Return (x_min, x_max, y_min, y_max) bounding box of a mobject."""
    return (
        float(mob.get_left()[0]),
        float(mob.get_right()[0]),
        float(mob.get_bottom()[1]),
        float(mob.get_top()[1]),
    )


def _boxes_overlap(
    a: tuple[float, float, float, float],
    b: tuple[float, float, float, float],
    pad: float = 0.0,
) -> bool:
    return not (
        a[1] + pad <= b[0]
        or b[1] + pad <= a[0]
        or a[3] + pad <= b[2]
        or b[3] + pad <= a[2]
    )


class VerticalShortScene(ThreeDScene):
    """True-3D base Manim Scene for native 9:16 vertical Shorts with 3-5-10-20s cadence & QC."""

    retention_beats: tuple[RetentionBeat, ...] = DEFAULT_RETENTION_BEATS
    caption_style: ShortsCaptionStyle = DEFAULT_CAPTION_STYLE

    def setup(self) -> None:
        super().setup()
        self._enforce_native_vertical_frame()
        self.beat_timeline: list[RetentionBeat] = list(self.retention_beats)
        self.word_cues: dict[str, float] = {b.beat_id: b.start_s for b in self.beat_timeline}
        self.sfx_events: list[dict] = []
        self._fixed_transient: list[Mobject] = []

        self.backdrop_group = self._build_studio_backdrop()
        self.backdrop_group.shift([0.0, 0.0, -2.0])
        self.add(self.backdrop_group)
        self.channel_logo = self.ensure_fixed_logo()
        self._tracked_content: list[Mobject] = []
        self._tracked_caption: Optional[Mobject] = None

    def _enforce_native_vertical_frame(self) -> None:
        config.frame_width = FRAME_WIDTH
        config.frame_height = FRAME_HEIGHT
        config.background_color = DARK_INDIGO
        self.camera.background_color = DARK_INDIGO
        if hasattr(self.camera, "frame_width"):
            self.camera.frame_width = FRAME_WIDTH
        if hasattr(self.camera, "frame_height"):
            self.camera.frame_height = FRAME_HEIGHT

    def _build_studio_backdrop(self) -> VGroup:
        """Subtle institutional dark indigo radial glow (never flat dull, never pure black)."""
        glow_top = Circle(
            radius=4.4,
            fill_color=INDIGO,
            fill_opacity=0.22,
            stroke_width=0,
        ).move_to([1.6, 5.2, 0.0])
        glow_mid = Circle(
            radius=3.8,
            fill_color=INDIGO,
            fill_opacity=0.14,
            stroke_width=0,
        ).move_to([-2.4, 0.4, 0.0])
        glow_gold = Circle(
            radius=2.1,
            fill_color=GOLD,
            fill_opacity=0.05,
            stroke_width=0,
        ).move_to([1.8, -1.6, 0.0])
        # Subtle top header separator line below the fixed logo band, strictly within safe X
        header_rule = Line(
            [SAFE_X_MIN, 5.40, 0.0],
            [SAFE_X_MAX, 5.40, 0.0],
            color=INDIGO,
            stroke_width=1.5,
            stroke_opacity=0.58,
        )
        bg = VGroup(glow_top, glow_mid, glow_gold, header_rule)
        bg.set_z_index(-10)
        return bg

    def ensure_fixed_logo(self) -> ImageMobject:
        """Pin full-color `brand/logo_nobg.png` (via components/layout.py) top-left in safe zone."""
        png_path = _rasterize_logo_png()
        if png_path is None or not Path(png_path).is_file():
            png_path = LOGO_PNG_PATH
        if not Path(png_path).is_file():
            raise FileNotFoundError(
                f"Full-color channel logo PNG not found at {png_path} (raw SVGMobject is forbidden)."
            )
        logo = ImageMobject(str(png_path))
        logo.scale_to_fit_width(LOGO_MAX_WIDTH)
        logo.move_to([LOGO_ANCHOR_X, LOGO_ANCHOR_Y, 0.0])
        # Clamp strictly below top status-bar margin
        if logo.get_top()[1] > TOP_MARGIN_Y:
            logo.shift(DOWN * (logo.get_top()[1] - TOP_MARGIN_Y))
        logo.set_z_index(1000)
        logo.logo_source_path = Path(png_path)
        self.add_fixed_in_frame_mobjects(logo)
        return logo

    def cue_sound(self, event_type: str, time_s: Optional[float] = None, note: str = "") -> dict:
        """Record an institutional SFX timeline hook compatible with `audio_master.py`."""
        ts = float(self.time if time_s is None else time_s)
        ev = {"type": event_type, "time_s": round(ts, 3), "note": note}
        self.sfx_events.append(ev)
        return ev

    def get_sfx_timeline(self) -> list[dict]:
        """Return recorded SFX timeline hooks."""
        return list(self.sfx_events)

    def sync_to_beat_end(self, beat_id: str, min_wait: float = 0.05) -> float:
        """Advance scene time to the end of `beat_id` so the Short spans the full retention cadence."""
        beat = next((b for b in self.beat_timeline if b.beat_id == beat_id), None)
        if beat is None:
            return 0.0
        remaining = beat.end_s - float(self.time)
        if remaining > min_wait:
            self.wait(remaining)
            return remaining
        return 0.0

    def place_hero(self, mob: Mobject, y_center: float = HERO_CENTER_Y) -> Mobject:
        """Relationally center a hero card/3D stack inside the platform-safe hero zone."""
        if mob.width > CONTENT_WIDTH and mob.width > 0:
            mob.scale_to_fit_width(CONTENT_WIDTH)
        max_h = HERO_Y_MAX - HERO_Y_MIN
        if mob.height > max_h and mob.height > 0:
            mob.scale_to_fit_height(max_h)
        mob.move_to([SAFE_CENTER_X, y_center, 0.0])
        # Clamp strictly within hero vertical band
        if mob.get_top()[1] > HERO_Y_MAX:
            mob.shift(DOWN * (mob.get_top()[1] - HERO_Y_MAX))
        if mob.get_bottom()[1] < HERO_Y_MIN:
            mob.shift(UP * (HERO_Y_MIN - mob.get_bottom()[1]))
        if mob not in self._tracked_content:
            self._tracked_content.append(mob)
        return mob

    def set_caption(self, caption_mob: Mobject) -> Mobject:
        """Track and pin a caption bar strictly above the >= 35% platform UI exclusion zone."""
        self._tracked_caption = caption_mob
        if caption_mob not in self._fixed_transient:
            self._fixed_transient.append(caption_mob)
        self.add_fixed_in_frame_mobjects(caption_mob)
        return caption_mob

    def clear_stage(self) -> None:
        """Remove all transient beat mobjects while preserving backdrop and fixed top-left logo."""
        keep = {self.backdrop_group, self.channel_logo}
        for fm in list(self._fixed_transient):
            if fm not in keep:
                self.remove_fixed_in_frame_mobjects(fm)
        self._fixed_transient = []
        to_remove = [m for m in list(self.mobjects) if m not in keep]
        if to_remove:
            self.remove(*to_remove)
        self._tracked_content = []
        self._tracked_caption = None

    def get_retention_metadata(self) -> list[dict]:
        """Return structured 3-5-10-20s retention beat cue metadata."""
        return [b.to_dict() for b in self.beat_timeline]

    def build_caption_cues(self) -> list[CaptionCue]:
        """Convert retention beats into timed RTL BiDi caption cues."""
        return [
            CaptionCue(
                start_s=b.start_s,
                end_s=b.end_s,
                text=b.cue_text,
                beat_id=b.beat_id,
            )
            for b in self.beat_timeline
            if b.cue_text.strip()
        ]

    def export_captions_vtt(self, language: str = "ar") -> str:
        """Export timed WebVTT captions (`Kind: captions`, `Language: ar`) for this Short."""
        return export_webvtt(self.build_caption_cues(), language=language)

    def export_captions_srt(self) -> str:
        """Export timed SubRip (.srt) captions for this Short."""
        return export_srt(self.build_caption_cues())

    def validate_vertical_layout(
        self,
        content_mobjects: Optional[Iterable[Mobject]] = None,
        caption_mobject: Optional[Mobject] = None,
    ) -> dict:
        """Validate 9:16 ratio, full-color PNG logo, >=35% bottom & >=17.8% right safe zones,
        collisions, post-scaling effective font size >= 42pt, strict Noto Kufi Arabic, & WCAG AA."""
        errors: list[str] = []

        # 1. Native 9:16 aspect ratio check
        fw = float(config.frame_width)
        fh = float(config.frame_height)
        frame_ratio = fw / fh
        if abs(frame_ratio - VERTICAL_ASPECT_RATIO) > 1e-3:
            errors.append(f"Frame aspect ratio {frame_ratio:.4f} is not native 9:16 (0.5625).")

        # 2. Full-color PNG top-left logo presence & safe placement
        logo = getattr(self, "channel_logo", None)
        fixed_mobs = getattr(self.camera, "fixed_in_frame_mobjects", [])
        logo_present = logo is not None and (logo in self.mobjects or logo in fixed_mobs)
        if not logo_present:
            errors.append("Fixed channel logo is missing from scene.")
            logo_box = None
        else:
            if isinstance(logo, SVGMobject) or not isinstance(logo, ImageMobject):
                errors.append(
                    f"Channel logo must be a full-color ImageMobject PNG, not {type(logo).__name__}."
                )
            logo_box = _bbox(logo)
            if logo_box[0] < SAFE_X_MIN - 0.05 or logo_box[1] > 0.0:
                errors.append(f"Channel logo X bounds {logo_box[:2]} not anchored top-left.")
            if logo_box[2] < 5.45 or logo_box[3] > TOP_MARGIN_Y + 0.05:
                errors.append(
                    f"Channel logo Y bounds {logo_box[2:]} outside top safe band (<= {TOP_MARGIN_Y})."
                )

        # 3. Inspect content mobjects against full platform UI safe zones
        items = list(content_mobjects) if content_mobjects is not None else list(self._tracked_content)
        cap = caption_mobject if caption_mobject is not None else self._tracked_caption

        all_audit_mobs: list[Mobject] = list(items)
        if cap is not None:
            all_audit_mobs.append(cap)

        for idx, mob in enumerate(items):
            bx = _bbox(mob)
            if bx[0] < SAFE_X_MIN - 0.05:
                errors.append(
                    f"Content[{idx}] left edge {bx[0]:.2f} invades left safe margin ({SAFE_X_MIN})."
                )
            if bx[1] > SAFE_X_MAX + 0.05:
                errors.append(
                    f"Content[{idx}] right edge {bx[1]:.2f} invades >=17.8% right rail ({SAFE_X_MAX})."
                )
            if bx[2] < PLATFORM_UI_EXCLUSION_Y - 0.02:
                errors.append(
                    f"Content[{idx}] bottom {bx[2]:.2f} invades >=35% bottom UI zone ({PLATFORM_UI_EXCLUSION_Y})."
                )
            if logo_box is not None and _boxes_overlap(bx, logo_box, pad=0.05):
                errors.append(f"Content[{idx}] collides with fixed top-left channel logo.")

        # 4. Caption zone & bright-frame contrast check
        caption_bf_contrast = None
        if cap is not None:
            cbx = _bbox(cap)
            if cbx[0] < SAFE_X_MIN - 0.05 or cbx[1] > SAFE_X_MAX + 0.05:
                errors.append(
                    f"Caption horizontal bounds ({cbx[0]:.2f}, {cbx[1]:.2f}) exceed safe X ({SAFE_X_MIN}, {SAFE_X_MAX})."
                )
            if cbx[2] < PLATFORM_UI_EXCLUSION_Y:
                errors.append(
                    f"Caption bottom {cbx[2]:.2f} invades >=35% bottom UI zone ({PLATFORM_UI_EXCLUSION_Y})."
                )
            if cbx[2] < CAPTION_Y_MIN - 0.10 or cbx[3] > CAPTION_Y_MAX + 0.15:
                errors.append(
                    f"Caption Y bounds ({cbx[2]:.2f}, {cbx[3]:.2f}) outside caption safe zone."
                )
            for idx, mob in enumerate(items):
                if _boxes_overlap(cbx, _bbox(mob), pad=0.04):
                    errors.append(f"Caption bar overlaps Content[{idx}].")

            bf = getattr(cap, "bright_frame_contrast", None)
            if isinstance(bf, dict):
                caption_bf_contrast = bf.get("contrast_ratio")
                if not bf.get("ok"):
                    errors.append(
                        f"Caption bright-frame contrast failed: {bf}."
                    )
            else:
                # Compute defensively if caption bar did not pre-attach metadata
                box_op = getattr(cap, "backing_opacity", 0.0)
                defensive = verify_caption_bright_frame_contrast(backing_opacity=box_op)
                caption_bf_contrast = defensive["contrast_ratio"]
                if not defensive["ok"]:
                    errors.append(
                        f"Caption backing opacity/contrast over #FFFFFF failed: {defensive}."
                    )

        # 5. Post-scaling effective font size >= 42pt, strict Noto Kufi Arabic, & WCAG 2.2 AA audit
        audited_fonts = 0
        audited_font_families = 0
        audited_contrasts = 0
        effective_sizes: list[float] = []
        has_three_d = any(
            getattr(m, "is_three_d", False)
            for root in all_audit_mobs
            for m in root.get_family()
        )

        for root in all_audit_mobs:
            for m in root.get_family():
                if isinstance(m, Text):
                    txt_val = getattr(m, "original_text", getattr(m, "text", ""))
                    if _ARABIC_CHAR_RE.search(str(txt_val)):
                        errors.append(
                            f"Forbidden manim.Text mobject with Arabic glyphs detected; use MarkupText with {AR_FONT!r}."
                        )
                    mob_font = getattr(m, "font", None)
                    if mob_font != AR_FONT:
                        errors.append(
                            f"Text mobject font {mob_font!r} is not strictly {AR_FONT!r}."
                        )
                    audited_font_families += 1
                    eff = measure_effective_font_size(m)
                    if eff is not None:
                        audited_fonts += 1
                        effective_sizes.append(eff)
                        if eff < MIN_ARABIC_FONT_SIZE - 0.05:
                            errors.append(
                                f"Post-scaling effective font size {eff:.2f}pt < {MIN_ARABIC_FONT_SIZE}pt."
                            )
                elif isinstance(m, MarkupText):
                    audited_font_families += 1
                    mob_font = getattr(m, "font", None)
                    mob_family = getattr(m, "font_family", mob_font)
                    if mob_font != AR_FONT or mob_family != AR_FONT:
                        errors.append(
                            f"MarkupText font {mob_font!r} / {mob_family!r} is not strictly {AR_FONT!r}."
                        )
                    eff = measure_effective_font_size(m)
                    if eff is not None:
                        audited_fonts += 1
                        effective_sizes.append(eff)
                        if eff < MIN_ARABIC_FONT_SIZE - 0.05:
                            errors.append(
                                f"Post-scaling effective font size {eff:.2f}pt < {MIN_ARABIC_FONT_SIZE}pt."
                            )

                for fg, bg in getattr(m, "_contrast_pairs", ()):
                    audited_contrasts += 1
                    if not wcag_ok(fg, bg, large=False):
                        ratio = contrast_ratio(fg, bg)
                        errors.append(f"WCAG AA failure: {fg} on {bg} ({ratio:.2f}:1 < 4.5:1).")

        return {
            "ok": len(errors) == 0,
            "errors": errors,
            "aspect_ratio": round(frame_ratio, 4),
            "audited_fonts": audited_fonts,
            "audited_font_families": audited_font_families,
            "audited_contrasts": audited_contrasts,
            "min_effective_font_size": min(effective_sizes) if effective_sizes else None,
            "caption_bright_frame_contrast": caption_bf_contrast,
            "has_three_d": has_three_d,
            "beats_count": len(self.beat_timeline),
        }


class IraqTrillionShortScene(VerticalShortScene):
    """Production-ready native 9:16 vertical Short with true-3D visuals and full 25s cadence.

    Topic: Iraq Digital Economy & Delivery Apps — 94% cash outside banks vs 5.5B sales & 82.5M tax ceiling.
    Demonstrates:
    - Full-color top-left PNG channel logo pinned via `add_fixed_in_frame_mobjects`.
    - Full >= 35% bottom & >= 17.8% right platform UI exclusion clearance.
    - True-3D components from `components/three_d.py` (`radial_gauge_3d`, `bar_chart_3d`).
    - Full 3-5-10-20s retention cadence (25s) with SFX timeline hooks and bright-frame-safe captions.
    """

    def construct(self) -> None:
        # Beat 1 (0-3s): HOOK_0_3S — First-second pocket/transaction hook
        hook = vertical_hook_card(
            question="تطبيقات التوصيل تصير أغلى؟",
            subline="حسبناها بالأرقام الرسمية",
            accent_color=GOLD,
            secondary_color=BLUE,
            icon_name="wallet",
            icon_pack="fa_pro/duotone",
        )
        caption_hook = vertical_caption_bar("هل ضرائب التطبيقات تزيد كلفة جيبك؟")
        self.place_hero(hook, y_center=2.25)
        self.set_caption(caption_hook)
        self.add(hook)
        self.cue_sound("hero_pop", note="HOOK_0_3S")
        self.play(short_pop_in(hook, scale=0.94), run_time=0.50)
        self.sync_to_beat_end("HOOK_0_3S")

        # Beat 2 (3-5s): PROMISE_3_5S — Official numbers verification promise
        self.clear_stage()
        promise_chart = vertical_3d_bar_chart(
            title="حجم التجارة مقابل سقف الضريبة",
            values=[5.5, 0.08],
            labels=["التجارة", "الضريبة"],
            colors=[GOLD, BLUE],
            icon_name="chart-column",
        )
        caption_promise = vertical_caption_bar("حسبناها بالوثائق والأرقام الرسمية")
        self.place_hero(promise_chart, y_center=2.20)
        self.set_caption(caption_promise)
        self.add(promise_chart)
        self.cue_sound("transition", note="PROMISE_3_5S")
        self.play(short_pop_in(promise_chart, scale=0.95), run_time=0.50)
        self.sync_to_beat_end("PROMISE_3_5S")

        # Beat 3 (5-10s): ESCALATE_5_10S — True-3D 94% Cash Outside Banks radial gauge
        self.clear_stage()
        gauge_3d_card = vertical_3d_metric_gauge(
            label="النقد خارج المصارف بالعراق",
            fraction=0.94,
            center_label="94",
            caption="بيانات البنك المركزي العراقي",
            accent_color=GOLD,
            secondary_color=BLUE,
            icon_name="coins",
            icon_pack="fa_pro/duotone",
        )
        caption_escalate = vertical_caption_bar("النقد 94% خارج المصارف بالعراق", allow_latin=True)
        self.place_hero(gauge_3d_card, y_center=2.20)
        self.set_caption(caption_escalate)
        self.add(gauge_3d_card)
        self.cue_sound("counter_tick", note="ESCALATE_5_10S")
        self.play(short_write_rtl(gauge_3d_card.label_mob), run_time=0.60)
        self.sync_to_beat_end("ESCALATE_5_10S")

        # Beat 4 (10-20s): PAYOFF_10_20S — Comparison 5.5B sales vs 82.5M tax ceiling
        self.clear_stage()
        comparison = vertical_comparison_card(
            title="المبيعات مقابل سقف الضريبة",
            right_label="حجم التجارة",
            right_value="5.5 مليار",
            left_label="سقف الضريبة",
            left_value="82.5 مليون",
            right_is_good=True,
            right_icon="circle-check",
            left_icon="circle-xmark",
        )
        caption_payoff = vertical_caption_bar("5.5 مليار مبيعات وسقف الضريبة محدود", allow_latin=True)
        self.place_hero(comparison, y_center=2.20)
        self.set_caption(caption_payoff)
        self.add(comparison)
        self.cue_sound("alert", note="PAYOFF_10_20S")
        self.play(short_pop_in(comparison, scale=0.96), run_time=0.55)
        self.sync_to_beat_end("PAYOFF_10_20S")

        # Beat 5 (20-25s): BRIDGE_OUTRO — Final Showcase Frame: True-3D 94% Gauge + Bridge CTA
        self.clear_stage()
        gauge_final = vertical_3d_metric_gauge(
            label="النقد خارج المصارف",
            fraction=0.94,
            center_label="94",
            caption="البنك المركزي العراقي",
            accent_color=GOLD,
            secondary_color=BLUE,
            icon_name="coins",
            icon_pack="fa_pro/duotone",
            outer_radius=1.08,
            inner_radius=0.72,
        )
        self.place_hero(gauge_final, y_center=2.40)
        caption_final = vertical_caption_bar("الحساب الكامل والاختبارات بالرابط")
        self.set_caption(caption_final)
        self.add(gauge_final)
        self.cue_sound("transition", note="BRIDGE_OUTRO")

        report = self.validate_vertical_layout(
            content_mobjects=[gauge_final],
            caption_mobject=caption_final,
        )
        if not report["ok"]:
            raise RuntimeError(
                "VerticalShortScene layout validation failed: " + "; ".join(report["errors"])
            )

        self.sync_to_beat_end("BRIDGE_OUTRO")
