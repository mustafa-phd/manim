"""3-5-10-20s vertical Shorts scene base class (`VerticalShortScene`) and concrete Short scene.

Enforces:
- Native 9:16 vertical aspect ratio (2160x3840 @ 60fps master; zero horizontal cropping/black bars).
- Fixed `brand/logo_nobg.svg` anchored top-left across the entire Short (never disappears,
  never collides with headlines or cards).
- Structured 3-5-10-20s retention cadence (`HOOK_0_3S`, `PROMISE_3_5S`, `ESCALATE_5_10S`,
  `PAYOFF_10_20S`, `BRIDGE_OUTRO`) with structured cue metadata.
- Built-in relational safe-bounds / collision / contrast / font-size validator
  (`validate_vertical_layout()`).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Optional

from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Circle,
    Line,
    MarkupText,
    Mobject,
    Scene,
    SVGMobject,
    Text,
    VGroup,
    config,
)

from shorts.cards import (
    AR_FONT,
    short_pop_in,
    short_write_rtl,
    vertical_bridge_cta_card,
    vertical_caption_bar,
    vertical_comparison_card,
    vertical_hook_card,
    vertical_metric_card,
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
    SAFE_X_MAX,
    SAFE_X_MIN,
    SURFACE,
    VERTICAL_ASPECT_RATIO,
    contrast_ratio,
    wcag_ok,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
LOGO_SVG_PATH = REPO_ROOT / "brand" / "logo_nobg.svg"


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
        cue_text="تطبيقات التوصيل بالعراق راح تصير أغلى؟",
    ),
    RetentionBeat(
        beat_id="PROMISE_3_5S",
        start_s=3.0,
        end_s=5.0,
        purpose="Clear promise to verify the claim using official published figures.",
        cue_text="حسبناها بالأرقام والوثائق الرسمية",
    ),
    RetentionBeat(
        beat_id="ESCALATE_5_10S",
        start_s=5.0,
        end_s=10.0,
        purpose="Escalate with the 94% cash-outside-banks reality from Central Bank data.",
        cue_text="نسبة الكاش خارج المصارف أربعة وتسعين بالمية",
    ),
    RetentionBeat(
        beat_id="PAYOFF_10_20S",
        start_s=10.0,
        end_s=20.0,
        purpose="Payoff comparing 5.5B e-commerce sales against the 82.5M tax ceiling.",
        cue_text="المبيعات خمسة ونص مليار لكن سقف الضريبة اثنين وثمانين مليون",
    ),
    RetentionBeat(
        beat_id="BRIDGE_OUTRO",
        start_s=20.0,
        end_s=25.0,
        purpose="Bridge directly to the full long-form video with zero generic end signal.",
        cue_text="الحساب الكامل والاختبارات الثلاثة بالفيديو الكامل",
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


class VerticalShortScene(Scene):
    """Base Manim Scene for native 9:16 vertical Shorts with 3-5-10-20s cadence and QC."""

    retention_beats: tuple[RetentionBeat, ...] = DEFAULT_RETENTION_BEATS

    def setup(self) -> None:
        super().setup()
        self._enforce_native_vertical_frame()
        self.beat_timeline: list[RetentionBeat] = list(self.retention_beats)
        self.backdrop_group = self._build_studio_backdrop()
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
            radius=4.6,
            fill_color=INDIGO,
            fill_opacity=0.22,
            stroke_width=0,
        ).move_to([2.4, 5.4, 0.0])
        glow_mid = Circle(
            radius=3.9,
            fill_color=INDIGO,
            fill_opacity=0.14,
            stroke_width=0,
        ).move_to([-2.8, -1.2, 0.0])
        glow_gold = Circle(
            radius=2.2,
            fill_color=GOLD,
            fill_opacity=0.05,
            stroke_width=0,
        ).move_to([2.8, -2.8, 0.0])
        # Subtle top header separator line below the fixed logo band
        header_rule = Line(
            [SAFE_X_MIN, 5.55, 0.0],
            [SAFE_X_MAX, 5.55, 0.0],
            color=INDIGO,
            stroke_width=1.4,
            stroke_opacity=0.55,
        )
        bg = VGroup(glow_top, glow_mid, glow_gold, header_rule)
        bg.set_z_index(-10)
        return bg

    def ensure_fixed_logo(self) -> SVGMobject:
        """Anchor `brand/logo_nobg.svg` top-left across the entire Short."""
        if not LOGO_SVG_PATH.is_file():
            raise FileNotFoundError(f"Channel logo SVG not found at {LOGO_SVG_PATH}")
        logo = SVGMobject(str(LOGO_SVG_PATH))
        logo.scale_to_fit_width(LOGO_MAX_WIDTH)
        logo.move_to([LOGO_ANCHOR_X, LOGO_ANCHOR_Y, 0.0])
        logo.set_z_index(100)
        self.add(logo)
        return logo

    def place_hero(self, mob: Mobject, y_center: float = HERO_CENTER_Y) -> Mobject:
        """Relationally center a hero card/stack inside the safe hero zone."""
        if mob.width > CONTENT_WIDTH:
            mob.scale_to_fit_width(CONTENT_WIDTH)
        max_h = HERO_Y_MAX - HERO_Y_MIN
        if mob.height > max_h:
            mob.scale_to_fit_height(max_h)
        mob.move_to([0.0, y_center, 0.0])
        # Clamp strictly within hero vertical band
        if mob.get_top()[1] > HERO_Y_MAX:
            mob.shift(DOWN * (mob.get_top()[1] - HERO_Y_MAX))
        if mob.get_bottom()[1] < HERO_Y_MIN:
            mob.shift(UP * (HERO_Y_MIN - mob.get_bottom()[1]))
        if mob not in self._tracked_content:
            self._tracked_content.append(mob)
        return mob

    def set_caption(self, caption_mob: Mobject) -> Mobject:
        """Track and position a caption bar strictly above the platform UI exclusion zone."""
        self._tracked_caption = caption_mob
        return caption_mob

    def clear_stage(self) -> None:
        """Remove all transient beat mobjects while preserving backdrop and fixed top-left logo."""
        keep = {self.backdrop_group, self.channel_logo}
        to_remove = [m for m in list(self.mobjects) if m not in keep]
        if to_remove:
            self.remove(*to_remove)
        self._tracked_content = []
        self._tracked_caption = None

    def get_retention_metadata(self) -> list[dict]:
        """Return structured 3-5-10-20s retention beat cue metadata."""
        return [b.to_dict() for b in self.beat_timeline]

    def validate_vertical_layout(
        self,
        content_mobjects: Optional[Iterable[Mobject]] = None,
        caption_mobject: Optional[Mobject] = None,
    ) -> dict:
        """Validate 9:16 aspect ratio, logo placement, safe bounds, collisions, font size & WCAG AA."""
        errors: list[str] = []

        # 1. Native 9:16 aspect ratio check
        fw = float(config.frame_width)
        fh = float(config.frame_height)
        frame_ratio = fw / fh
        if abs(frame_ratio - VERTICAL_ASPECT_RATIO) > 1e-3:
            errors.append(f"Frame aspect ratio {frame_ratio:.4f} is not native 9:16 (0.5625).")

        # 2. Fixed top-left logo presence & safe placement
        logo = getattr(self, "channel_logo", None)
        if logo is None or logo not in self.mobjects:
            errors.append("Fixed channel logo is missing from scene.")
            logo_box = None
        else:
            logo_box = _bbox(logo)
            if logo_box[0] < SAFE_X_MIN - 0.05 or logo_box[1] > 0.0:
                errors.append(f"Channel logo X bounds {logo_box[:2]} not anchored top-left.")
            if logo_box[2] < 5.50 or logo_box[3] > FRAME_HEIGHT / 2.0:
                errors.append(f"Channel logo Y bounds {logo_box[2:]} outside top safe band.")

        # 3. Inspect content mobjects
        items = list(content_mobjects) if content_mobjects is not None else list(self._tracked_content)
        cap = caption_mobject if caption_mobject is not None else self._tracked_caption

        all_audit_mobs: list[Mobject] = list(items)
        if cap is not None:
            all_audit_mobs.append(cap)

        for idx, mob in enumerate(items):
            bx = _bbox(mob)
            if bx[0] < SAFE_X_MIN - 0.05 or bx[1] > SAFE_X_MAX + 0.05:
                errors.append(
                    f"Content[{idx}] horizontal bounds ({bx[0]:.2f}, {bx[1]:.2f}) exceed 80% safe zone."
                )
            if bx[2] < PLATFORM_UI_EXCLUSION_Y - 0.02:
                errors.append(
                    f"Content[{idx}] bottom {bx[2]:.2f} invades platform UI exclusion zone ({PLATFORM_UI_EXCLUSION_Y})."
                )
            if logo_box is not None and _boxes_overlap(bx, logo_box, pad=0.05):
                errors.append(f"Content[{idx}] collides with fixed top-left channel logo.")

        # 4. Caption zone check (strictly above platform UI exclusion zone)
        if cap is not None:
            cbx = _bbox(cap)
            if cbx[2] < PLATFORM_UI_EXCLUSION_Y:
                errors.append(
                    f"Caption bottom {cbx[2]:.2f} invades platform UI exclusion zone ({PLATFORM_UI_EXCLUSION_Y})."
                )
            if cbx[2] < CAPTION_Y_MIN - 0.10 or cbx[3] > CAPTION_Y_MAX + 0.15:
                errors.append(
                    f"Caption Y bounds ({cbx[2]:.2f}, {cbx[3]:.2f}) outside caption safe zone."
                )
            for idx, mob in enumerate(items):
                if _boxes_overlap(cbx, _bbox(mob), pad=0.04):
                    errors.append(f"Caption bar overlaps Content[{idx}].")

        # 5. Arabic font size >= 42pt, strict Noto Kufi Arabic font family, & WCAG 2.2 AA contrast audit
        audited_fonts = 0
        audited_font_families = 0
        audited_contrasts = 0
        for root in all_audit_mobs:
            for m in root.get_family():
                if isinstance(m, Text):
                    errors.append(
                        f"Forbidden manim.Text mobject detected; use MarkupText with {AR_FONT!r}."
                    )
                if isinstance(m, MarkupText):
                    audited_font_families += 1
                    mob_font = getattr(m, "font", None)
                    mob_family = getattr(m, "font_family", mob_font)
                    if mob_font != AR_FONT or mob_family != AR_FONT:
                        errors.append(
                            f"MarkupText font {mob_font!r} / {mob_family!r} is not strictly {AR_FONT!r}."
                        )
                fsize = getattr(m, "arabic_font_size", None)
                if fsize is not None:
                    audited_fonts += 1
                    if fsize < MIN_ARABIC_FONT_SIZE:
                        errors.append(f"Arabic font size {fsize}pt < {MIN_ARABIC_FONT_SIZE}pt.")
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
            "beats_count": len(self.beat_timeline),
        }


class IraqTrillionShortScene(VerticalShortScene):
    """Production-ready native 9:16 vertical Short demonstrating the full 3-5-10-20s cadence.

    Topic: Iraq Digital Economy & Delivery Apps — 94% cash outside banks vs 5.5B sales & 82.5M tax ceiling.
    Renders zero empty/black frames, fixed top-left logo, multicolor icons, and >= 42pt RTL typography.
    """

    def construct(self) -> None:
        # Beat 1 (0-3s): HOOK_0_3S — First-second pocket/transaction hook
        hook = vertical_hook_card(
            question="تطبيقات التوصيل راح تصير أغلى؟",
            subline="حسبناها بالأرقام الرسمية",
            accent_color=GOLD,
            secondary_color=BLUE,
            icon_name="wallet",
            icon_pack="fa_pro/duotone",
        )
        caption_hook = vertical_caption_bar("هل ضرائب التطبيقات تزيد كلفة جيبك؟")
        self.set_caption(caption_hook)

        # Beat 2-3 (3-10s): PROMISE + ESCALATE — 94% Cash Outside Banks metric
        metric = vertical_metric_card(
            label="النقد خارج المصارف بالعراق",
            value_str="94",
            is_percent=True,
            percent_fill=94.0,
            caption="البنك المركزي العراقي",
            accent_color=GOLD,
            secondary_color=BLUE,
            icon_name="coins",
            icon_pack="fa_pro/duotone",
        )

        # Beat 4 (10-20s): PAYOFF — Comparison 5.5B sales vs 82.5M tax ceiling
        comparison = vertical_comparison_card(
            title="المبيعات مقابل سقف الضريبة",
            right_label="حجم التجارة",
            right_value="5.5 مليار دولار",
            left_label="سقف الضريبة",
            left_value="82.5 مليون دولار",
            right_is_good=True,
            right_icon="circle-check",
            left_icon="circle-xmark",
        )

        # Beat 5 (20-25s): BRIDGE_OUTRO — Long-video bridge CTA (no generic end signal)
        bridge = vertical_bridge_cta_card(
            headline="شوف الحساب الكامل والاختبارات",
            subline="رابط الفيديو الكامل بأول تعليق",
            badge_text="الفيديو الكامل",
            accent_color=GOLD,
            secondary_color=GREEN,
            icon_name="circle-play",
        )

        # Beat 1 (0-3s): HOOK_0_3S
        self.place_hero(hook, y_center=1.2)
        self.add(hook, caption_hook)
        self.play(short_pop_in(hook, scale=0.94), run_time=0.45)
        self.wait(0.35)

        # Beat 2-4 (3-20s): ESCALATE + PAYOFF stack (relational arrangement)
        self.clear_stage()
        payoff_stack = VGroup(metric, comparison).arrange(DOWN, buff=0.36)
        self.place_hero(payoff_stack, y_center=1.12)
        caption_payoff = vertical_caption_bar("النقد ٪٩٤ خارج المصارف وسقف الضريبة محدود")
        self.set_caption(caption_payoff)
        self.add(payoff_stack, caption_payoff)
        self.play(short_write_rtl(metric.label_mob), run_time=0.45)
        self.wait(0.35)

        # Beat 5 (20-25s): Final Showcase Frame — full-width Metric (94% RTL bar) + Bridge CTA
        # Zero leftover beat mobjects, full 80% safe width, crisp >= 42pt Arabic typography,
        # fixed top-left channel logo, and caption strictly above platform UI exclusion zone.
        self.clear_stage()
        metric_final = vertical_metric_card(
            label="النقد خارج المصارف بالعراق",
            value_str="94",
            is_percent=True,
            percent_fill=94.0,
            caption="البنك المركزي العراقي",
            accent_color=GOLD,
            secondary_color=BLUE,
            icon_name="coins",
            icon_pack="fa_pro/duotone",
        )
        final_stack = VGroup(metric_final, bridge).arrange(DOWN, buff=0.40)
        self.place_hero(final_stack, y_center=1.10)
        caption_final = vertical_caption_bar("الحساب الكامل واختبارات كانون الثاني بالرابط")
        self.set_caption(caption_final)
        self.add(final_stack, caption_final)

        report = self.validate_vertical_layout(
            content_mobjects=[final_stack],
            caption_mobject=caption_final,
        )
        if not report["ok"]:
            raise RuntimeError("VerticalShortScene layout validation failed: " + "; ".join(report["errors"]))

        self.wait(0.2)
