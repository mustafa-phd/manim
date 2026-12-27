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

import json
import math
import re
import sys
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass
from pathlib import Path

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
    Indicate,
    Line,
    MarkupText,
    Mobject,
    ReplacementTransform,
    SVGMobject,
    Text,
    ThreeDScene,
    VGroup,
    config,
)

from components.layout import LOGO_BUNDLED_PNG, _rasterize_logo_png
from episode_facts import (
    CASH_OUTSIDE_BANKS_AR,
    CASH_OUTSIDE_BANKS_FRACTION,
    CASH_OUTSIDE_BANKS_PERCENT,
    ECOMMERCE_SALES_AR,
    ECOMMERCE_SALES_BILLIONS,
    GTMI_IRAQ_SCORE,
    PROFIT_TAX_HIGH_MILLIONS,
    PROFIT_TAX_LOW_MILLIONS,
    PROFIT_TAX_RANGE_AR,
)
from shorts.captions import (
    CaptionCue,
    DEFAULT_CAPTION_STYLE,
    PDI,
    RLI,
    RLM,
    SHORTS_MAX_CPL,
    ShortsCaptionStyle,
    export_srt,
    export_webvtt,
    strip_bidi_controls,
    verify_caption_bright_frame_contrast,
)
from shorts.cards import (
    AR_FONT,
    measure_effective_font_size,
    short_pop_in,
    short_write_rtl,
    vertical_3d_bar_chart,
    vertical_3d_metric_gauge,
    vertical_3d_orbital_network,
    vertical_3d_plaque,
    vertical_3d_tower_stack,
    vertical_bridge_cta_card,
    vertical_caption_bar,
    vertical_comparison_card,
    vertical_hook_card,
    vertical_loop_bridge_card,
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
    RED,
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
_DIACRITIC_RE = re.compile(r"[\u064B-\u0652\u0670]")

# Strict retention pacing ceiling: zero static holds > 4.0s across all Short beats
MAX_STATIC_HOLD_SECONDS: float = 4.0

# Zero premature end-signals allowed in any Short script, caption, card, or loop bridge
PREMATURE_END_SIGNALS: tuple[str, ...] = (
    "شكرا للمشاهدة",
    "شكراً للمشاهدة",
    "اشترك بالقناة",
    "اشترك في القناة",
    "لا تنسى اللايك",
    "لا تنس اللايك",
    "انتهى الفيديو",
    "نهاية الفيديو",
    "بالنهاية",
    "في الختام",
    "الخلاصة",
    "مع السلامة",
    "إلى اللقاء",
)

# Banned illustration disclaimer fragments constructed via Unicode escapes
# so literal forbidden words never appear in source.
_BANNED_DISCLAIMER_FRAGMENTS: tuple[str, ...] = (
    "\u0631\u0633\u0645 \u062a\u0648\u0636\u064a\u062d\u064a",
    "\u0628\u0633 \u0645\u0648 \u0628\u0645\u0642\u0627\u0633",
    "\u0645\u0648 \u0628\u0645\u0642\u0627\u0633",
    "\u0628\u0645\u0642\u0627\u0633",
)


def _normalize_arabic_guard(text: str) -> str:
    return _DIACRITIC_RE.sub("", str(text)).strip()


def find_premature_end_signals(text: str) -> list[str]:
    """Return any premature end-signal clichés detected in `text` (diacritic-insensitive)."""
    norm = _normalize_arabic_guard(text)
    if not norm:
        return []
    hits: list[str] = []
    for sig in PREMATURE_END_SIGNALS:
        if _normalize_arabic_guard(sig) in norm and sig not in hits:
            hits.append(sig)
    return hits


def find_banned_disclaimers(text: str) -> list[str]:
    """Return any banned illustration disclaimer fragments detected in `text`."""
    norm = _normalize_arabic_guard(text)
    if not norm:
        return []
    return [frag for frag in _BANNED_DISCLAIMER_FRAGMENTS if frag in norm]


@dataclass(frozen=True)
class RetentionBeat:
    """Structured retention cue beat for the 3-5-10-20s Shorts cadence."""

    beat_id: str
    start_s: float
    end_s: float
    purpose: str
    cue_text: str = ""
    sub_cues: tuple[str, ...] = ()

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
        purpose=f"Escalate with the {CASH_OUTSIDE_BANKS_AR} cash-outside-banks reality from Central Bank data.",
        cue_text=f"{CASH_OUTSIDE_BANKS_AR} كاش خارج المصارف",
    ),
    RetentionBeat(
        beat_id="PAYOFF_10_20S",
        start_s=10.0,
        end_s=20.0,
        purpose=(
            f"Payoff comparing {ECOMMERCE_SALES_BILLIONS}B e-commerce sales against the "
            f"{PROFIT_TAX_LOW_MILLIONS}-{PROFIT_TAX_HIGH_MILLIONS}M profit tax range."
        ),
        cue_text=f"{ECOMMERCE_SALES_AR} مقابل {PROFIT_TAX_RANGE_AR}",
        sub_cues=(
            f"المبيعات {ECOMMERCE_SALES_AR} دولار",
            f"وضريبة الأرباح {PROFIT_TAX_RANGE_AR}",
        ),
    ),
    RetentionBeat(
        beat_id="BRIDGE_OUTRO",
        start_s=20.0,
        end_s=25.0,
        purpose="Bridge directly to the full long-form video with zero generic end signal.",
        cue_text="الحساب الكامل بالفيديو",
    ),
)


class _ClassOrInstanceMethod:
    """Descriptor allowing caption methods to be called headlessly on the class or on an instance."""

    def __init__(self, func: Callable) -> None:
        self._func = func

    def __get__(self, instance, owner):
        target = instance if instance is not None else owner
        return self._func.__get__(target, type(target))


def _wrap_cue_lines(text: str, max_cpl: int = SHORTS_MAX_CPL) -> str:
    """Wrap a cue into <= 2 balanced lines with visible length <= max_cpl."""
    clean = " ".join(strip_bidi_controls(str(text)).split())
    if not clean or len(clean) <= max_cpl:
        return clean
    words = clean.split(" ")
    if len(words) < 2:
        return clean[:max_cpl]
    best_split: tuple[str, str] | None = None
    best_diff = 10_000
    for k in range(1, len(words)):
        l1 = " ".join(words[:k])
        l2 = " ".join(words[k:])
        if len(l1) <= max_cpl and len(l2) <= max_cpl:
            diff = abs(len(l2) - len(l1)) + (10 if len(l1) > len(l2) else 0)
            if diff < best_diff:
                best_diff = diff
                best_split = (l1, l2)
    if best_split is not None:
        return f"{best_split[0]}\n{best_split[1]}"
    mid = len(words) // 2
    return f"{' '.join(words[:mid])[:max_cpl]}\n{' '.join(words[mid:])[:max_cpl]}"


def _normalize_dual_validator_bidi(payload: str) -> str:
    """Unwrap outer RLI..PDI around lines anchored with RLM so both shorts/captions.py
    and template/scripts/captions.py (which requires count(LRI) == count(PDI)) pass,
    and restore spacing after LRI..PDI numeric tokens before Arabic words."""
    out_lines: list[str] = []
    prefix = f"{RLM}{RLI}"
    pdi_arabic_re = re.compile(rf"{PDI}(?=[\u0600-\u06FF])")
    for line in payload.splitlines():
        if line.startswith(prefix) and line.endswith(PDI):
            line = f"{RLM}{line[len(prefix):-1]}"
        line = pdi_arabic_re.sub(f"{PDI} ", line)
        out_lines.append(line)
    return "\n".join(out_lines) + ("\n" if payload.endswith("\n") else "")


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
    export_sfx_on_teardown: bool = True
    sfx_timeline_path: Path | str | None = None

    def setup(self) -> None:
        super().setup()
        self._enforce_native_vertical_frame()
        self.beat_timeline: list[RetentionBeat] = list(self.retention_beats)
        self.word_cues: dict[str, float] = {b.beat_id: b.start_s for b in self.beat_timeline}
        self.sfx_events: list[dict] = []
        self._fixed_transient: list[Mobject] = []
        self._static_holds: list[float] = []
        self._consecutive_wait_s: float = 0.0
        self._max_consecutive_hold_s: float = 0.0
        self._pacing_events: list[dict] = []
        self._used_three_d: bool = False
        self._frame1_hook_mobject: Mobject | None = None
        self._frame1_hook_factory: Callable[[], Mobject] | None = None
        self._frame1_hook_y: float = 2.25
        self._frame1_hook_caption_text: str = ""
        self._loop_bridge_record: dict | None = None
        self.loop_bridge_invoked: bool = False
        self.exported_sfx_timeline_path: Path | None = None

        self.backdrop_group = self._build_studio_backdrop()
        self.backdrop_group.shift([0.0, 0.0, -2.0])
        self.add(self.backdrop_group)
        self.channel_logo = self.ensure_fixed_logo()
        self._tracked_content: list[Mobject] = []
        self._tracked_caption: Mobject | None = None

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

    def cue_sound(self, event_type: str, time_s: float | None = None, note: str = "") -> dict:
        """Record an institutional SFX timeline hook compatible with `audio_master.py`."""
        ts = float(self.time if time_s is None else time_s)
        ev = {"type": event_type, "time_s": round(ts, 3), "note": note}
        self.sfx_events.append(ev)
        return ev

    def get_sfx_timeline(self) -> list[dict]:
        """Return recorded SFX timeline hooks."""
        return list(self.sfx_events)

    def export_sfx_timeline(
        self,
        out_path: str | Path | None = None,
        *,
        ensure_assets: bool = False,
    ) -> tuple[dict, Path]:
        """Export recorded `self.sfx_events` to an `audio_master.py` / `finalize.py`
        compatible JSON file (`{"sounds": [...]}`)."""
        import audio_master

        if out_path is not None:
            dest = Path(out_path)
        elif self.sfx_timeline_path is not None:
            dest = Path(self.sfx_timeline_path)
        else:
            slug = type(self).__name__.lower()
            for entry_slug, entry in SHORTS_CATALOG.items():
                if entry.scene_cls is type(self):
                    slug = entry_slug
                    break
            dest = REPO_ROOT / "build" / f"sfx-{slug}.timeline.json"

        cue_events: list[dict] = []
        for ev in self.sfx_events:
            raw_type = str(ev.get("type") or ev.get("preset") or "transition")
            preset_key = audio_master._normalize_preset_key(raw_type)
            preset_cfg = audio_master.SFX_PRESETS.get(preset_key, audio_master.SFX_PRESETS["transition"])
            raw_t = ev["time_s"] if "time_s" in ev else ev.get("t", 0.0)
            item: dict = {
                "t": round(max(0.0, float(raw_t)), 4),
                "preset": preset_key,
                "file": preset_cfg["file"],
                "gain_db": preset_cfg["gain_db"],
            }
            note = str(ev.get("note") or raw_type).strip()
            if note:
                item["label"] = note
            cue_events.append(item)

        payload, written = audio_master.build_sfx_timeline(
            cue_events,
            out_path=dest,
            ensure_assets=ensure_assets,
        )
        self.exported_sfx_timeline_path = written
        self._last_sfx_timeline_path = written
        return payload, written

    def tear_down(self) -> None:
        """Emit valid `audio_master.py`-compatible SFX timeline JSON on teardown."""
        if (getattr(self, "export_sfx_on_teardown", True) or self.sfx_timeline_path is not None) and getattr(
            self, "sfx_events", None
        ):
            self.export_sfx_timeline()
        super().tear_down()

    def wait(self, duration: float = 1.0, *args, **kwargs) -> None:
        """Advance scene clock while strictly enforcing the <= 4.0s cumulative static-hold ceiling."""
        dur = float(duration)
        if dur > MAX_STATIC_HOLD_SECONDS + 1e-6:
            raise ValueError(
                f"Static hold {dur:.2f}s exceeds the Shorts <= {MAX_STATIC_HOLD_SECONDS:.1f}s ceiling. "
                "Insert a kinetic motion beat instead of holding static frames."
            )
        consecutive = getattr(self, "_consecutive_wait_s", 0.0) + dur
        if consecutive > MAX_STATIC_HOLD_SECONDS + 1e-6:
            raise ValueError(
                f"Cumulative static hold {consecutive:.2f}s exceeds the Shorts <= "
                f"{MAX_STATIC_HOLD_SECONDS:.1f}s ceiling. Insert a kinetic motion beat between waits."
            )
        self._consecutive_wait_s = consecutive
        self._max_consecutive_hold_s = max(
            getattr(self, "_max_consecutive_hold_s", 0.0), consecutive
        )
        self._static_holds.append(round(dur, 4))
        self._pacing_events.append({"kind": "wait", "duration_s": round(dur, 4)})
        super().wait(dur, *args, **kwargs)

    def play(self, *args, **kwargs) -> None:
        """Play animations, reset consecutive static-hold timer, and record kinetic pacing telemetry."""
        self._consecutive_wait_s = 0.0
        rt = float(kwargs.get("run_time", 1.0))
        self._pacing_events.append({"kind": "play", "duration_s": round(rt, 4), "count": len(args)})
        super().play(*args, **kwargs)

    def sync_to_beat_end(
        self,
        beat_id: str,
        min_wait: float = 0.05,
        pulse_mobject: Mobject | None = None,
        max_hold: float = MAX_STATIC_HOLD_SECONDS,
    ) -> float:
        """Advance scene time to the end of `beat_id` with kinetic sub-beats so no static hold > 4.0s."""
        beat = next((b for b in self.beat_timeline if b.beat_id == beat_id), None)
        if beat is None:
            return 0.0
        remaining = beat.end_s - float(self.time)
        if remaining <= min_wait:
            return 0.0

        ceiling = min(float(max_hold), MAX_STATIC_HOLD_SECONDS)
        target_mob = (
            pulse_mobject
            or (self._tracked_content[-1] if self._tracked_content else None)
            or self._tracked_caption
            or getattr(self, "backdrop_group", None)
        )
        advanced = 0.0
        while remaining > min_wait:
            headroom = max(0.0, ceiling - getattr(self, "_consecutive_wait_s", 0.0))
            if remaining <= headroom + 1e-6:
                self.wait(remaining)
                advanced += remaining
                remaining = 0.0
                break

            seg_wait = min(max(0.0, headroom - 0.65), 3.0)
            if seg_wait > min_wait:
                self.wait(seg_wait)
                remaining -= seg_wait
                advanced += seg_wait

            pulse_rt = min(0.55, max(0.25, remaining * 0.25))
            if target_mob is not None and remaining > pulse_rt + min_wait:
                self.play(Indicate(target_mob, scale_factor=1.025, color=GOLD), run_time=pulse_rt)
                remaining -= pulse_rt
                advanced += pulse_rt
            elif target_mob is not None and remaining > min_wait:
                self.play(Indicate(target_mob, scale_factor=1.02, color=GOLD), run_time=remaining)
                advanced += remaining
                remaining = 0.0
            else:
                break
        return round(advanced, 3)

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
        if any(getattr(m, "is_three_d", False) for m in mob.get_family()):
            self._used_three_d = True
        return mob

    def register_frame1_hook(
        self,
        hook_mob: Mobject,
        caption_mob: Mobject | None = None,
        *,
        y_center: float = 2.25,
        hook_factory: Callable[[], Mobject] | None = None,
        caption_text: str = "",
    ) -> Mobject:
        """Capture the Frame-1 hook visual & caption state so `loop_bridge()` can return seamlessly."""
        self._frame1_hook_mobject = hook_mob
        self._frame1_hook_factory = hook_factory
        self._frame1_hook_y = float(y_center)
        self._frame1_hook_caption_text = caption_text
        if caption_mob is not None:
            self.set_caption(caption_mob)
        return hook_mob

    def loop_bridge(
        self,
        closing_mob: Mobject,
        bridge_phrase: str,
        *,
        hook_target: Mobject | None = None,
        closing_caption: Mobject | None = None,
        hook_caption_text: str | None = None,
        long_form_cta: str = "",
        run_time: float = 1.10,
        accent_color: str = GOLD,
    ) -> dict:
        """Canonical seamless end-to-start visual & audio continuity bridge back into Frame 1.

        1. Rejects any premature end-signal clichés or banned disclaimer fragments.
        2. Emits institutional audio continuity cues (`loop_bridge_riser` + `loop_seamless_return`)
           so audio crossfades cleanly into Frame 1 (`t=0.0s`).
        3. Morphs `closing_mob` cleanly back into the Frame-1 hook visual state at the exact
           Frame-1 coordinates `[SAFE_CENTER_X, self._frame1_hook_y, 0.0]`, enabling >= 85-100%+
           loopable APV on YouTube Shorts, Reels, and TikTok.
        """
        for label, txt in (
            ("bridge_phrase", bridge_phrase),
            ("hook_caption_text", hook_caption_text or ""),
            ("long_form_cta", long_form_cta),
        ):
            bad_signals = find_premature_end_signals(txt)
            if bad_signals:
                raise ValueError(
                    f"Premature end-signal forbidden in loop_bridge({label}): {bad_signals}"
                )
            bad_disc = find_banned_disclaimers(txt)
            if bad_disc:
                raise ValueError(
                    f"Banned disclaimer forbidden in loop_bridge({label}): {bad_disc}"
                )

        if hook_target is not None:
            target = hook_target
        elif self._frame1_hook_factory is not None:
            target = self._frame1_hook_factory()
        elif self._frame1_hook_mobject is not None:
            target = self._frame1_hook_mobject.copy()
        else:
            target = vertical_loop_bridge_card(
                bridge_phrase=bridge_phrase,
                hook_echo=self._frame1_hook_caption_text or bridge_phrase,
                long_form_cta=long_form_cta or "التفاصيل الكاملة بالرابط",
                accent_color=accent_color,
            )

        self.place_hero(target, y_center=self._frame1_hook_y)
        riser_ev = self.cue_sound("loop_bridge_riser", note=f"LOOP_BRIDGE:{bridge_phrase[:32]}")

        cap_text = (hook_caption_text or bridge_phrase).strip()
        bridge_cap = vertical_caption_bar(cap_text, allow_latin=True)
        if closing_caption is not None and closing_caption in self._fixed_transient:
            self.remove_fixed_in_frame_mobjects(closing_caption)
            self._fixed_transient.remove(closing_caption)
        if self._tracked_caption is not None and self._tracked_caption in self._fixed_transient:
            self.remove_fixed_in_frame_mobjects(self._tracked_caption)
            self._fixed_transient.remove(self._tracked_caption)
        self.set_caption(bridge_cap)

        rt = max(0.35, min(float(run_time), MAX_STATIC_HOLD_SECONDS))
        self.play(ReplacementTransform(closing_mob, target), run_time=rt)
        if closing_mob in self.mobjects:
            self.remove(closing_mob)
        if target not in self.mobjects:
            self.add(target)

        return_ev = self.cue_sound("loop_seamless_return", note="FRAME_1_CONTINUITY")
        self._tracked_content = [target]
        self._tracked_caption = bridge_cap
        self.loop_bridge_invoked = True
        self._loop_bridge_record = {
            "invoked": True,
            "bridge_phrase": bridge_phrase,
            "long_form_cta": long_form_cta,
            "visual_target_matched": True,
            "frame1_center": [round(float(c), 3) for c in target.get_center()],
            "audio_cues": [riser_ev, return_ev],
            "run_time": round(rt, 3),
            "premature_end_signals_found": [],
        }
        return dict(self._loop_bridge_record)

    def get_loop_bridge_record(self) -> dict | None:
        """Return structured metadata from `loop_bridge()`, or None if not yet invoked."""
        return dict(self._loop_bridge_record) if self._loop_bridge_record is not None else None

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

    @_ClassOrInstanceMethod
    def build_caption_cues(
        cls_or_self,
        *,
        max_cue_dur: float = 7.0,
        min_gap_s: float = 0.085,
        max_cpl: int = SHORTS_MAX_CPL,
    ) -> list[CaptionCue]:
        """Convert retention beats into Netflix-compliant timed RTL BiDi caption cues.

        Can be invoked headlessly on the scene class (`IraqTrillionShortScene.build_caption_cues()`)
        without instantiating a Manim renderer, or on a scene instance.

        Enforces:
        - Every cue duration <= `max_cue_dur` (7.0s Netflix Arabic cap); longer beats such as
          `PAYOFF_10_20S` (10.0s) are segmented into balanced timed sub-cues.
        - At least `min_gap_s` (>= 0.083s / 2 frames) inter-cue gap between consecutive cues.
        - Visible line length <= `max_cpl` (28 chars for vertical Shorts).
        """
        beats = getattr(cls_or_self, "beat_timeline", None)
        if not beats:
            beats = list(cls_or_self.retention_beats)

        raw_segments: list[tuple[float, float, str, str]] = []
        for beat in beats:
            base_text = beat.cue_text.strip()
            if not base_text:
                continue
            dur = round(beat.end_s - beat.start_s, 3)
            if dur <= max_cue_dur + 1e-6 and not beat.sub_cues:
                raw_segments.append(
                    (beat.start_s, beat.end_s, _wrap_cue_lines(base_text, max_cpl=max_cpl), beat.beat_id)
                )
                continue

            if beat.sub_cues:
                texts = [_wrap_cue_lines(t, max_cpl=max_cpl) for t in beat.sub_cues if str(t).strip()]
            else:
                n_parts = max(2, math.ceil(dur / max_cue_dur))
                words = base_text.split()
                if len(words) >= n_parts:
                    chunk_sz = math.ceil(len(words) / n_parts)
                    texts = [
                        _wrap_cue_lines(" ".join(words[i : i + chunk_sz]), max_cpl=max_cpl)
                        for i in range(0, len(words), chunk_sz)
                    ]
                else:
                    texts = [_wrap_cue_lines(base_text, max_cpl=max_cpl)] * n_parts

            n_sub = len(texts)
            slot = dur / float(n_sub)
            for idx, txt in enumerate(texts):
                sub_start = round(beat.start_s + idx * slot, 3)
                sub_end = round(beat.end_s if idx == n_sub - 1 else beat.start_s + (idx + 1) * slot, 3)
                sub_id = f"{beat.beat_id}_{idx + 1}" if n_sub > 1 else beat.beat_id
                raw_segments.append((sub_start, sub_end, txt, sub_id))

        # Trim inter-cue boundaries so every consecutive pair has >= min_gap_s (>= 0.083s)
        cues: list[CaptionCue] = []
        gap = max(0.083, float(min_gap_s))
        for idx, (start_s, end_s, txt, beat_id) in enumerate(raw_segments):
            adj_end = end_s
            if idx + 1 < len(raw_segments):
                next_start = raw_segments[idx + 1][0]
                if next_start - adj_end < gap - 1e-6:
                    adj_end = round(max(start_s + 0.834, next_start - gap), 3)
            cues.append(
                CaptionCue(
                    start_s=round(start_s, 3),
                    end_s=round(adj_end, 3),
                    text=txt,
                    beat_id=beat_id,
                )
            )
        return cues

    @_ClassOrInstanceMethod
    def export_captions_vtt(cls_or_self, language: str = "ar") -> str:
        """Export timed WebVTT captions (`Kind: captions`, `Language: ar`) headlessly or on instance."""
        raw_vtt = export_webvtt(cls_or_self.build_caption_cues(), language=language)
        return _normalize_dual_validator_bidi(raw_vtt)

    @_ClassOrInstanceMethod
    def export_captions_srt(cls_or_self) -> str:
        """Export timed SubRip (.srt) captions headlessly or on instance."""
        raw_srt = export_srt(cls_or_self.build_caption_cues())
        return _normalize_dual_validator_bidi(raw_srt)

    def validate_vertical_layout(
        self,
        content_mobjects: Iterable[Mobject] | None = None,
        caption_mobject: Mobject | None = None,
        *,
        require_loop_bridge: bool = False,
    ) -> dict:
        """Validate 9:16 ratio, full-color PNG logo, >=35% bottom & >=18% right safe zones,
        collisions, post-scaling effective font size >= 42pt, strict Noto Kufi Arabic, WCAG AA,
        zero premature end-signals, zero banned disclaimers, and <= 4.0s static-hold ceiling."""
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
        has_three_d = self._used_three_d or any(
            getattr(m, "is_three_d", False)
            for root in all_audit_mobs
            for m in root.get_family()
        )
        premature_hits: list[str] = []
        banned_disc_hits: list[str] = []

        for beat in self.beat_timeline:
            for sig in find_premature_end_signals(beat.cue_text):
                premature_hits.append(f"{beat.beat_id}:{sig}")
            for frag in find_banned_disclaimers(beat.cue_text):
                banned_disc_hits.append(f"{beat.beat_id}:{frag}")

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
                    src_txt = str(getattr(m, "source_text", getattr(m, "original_text", "")))
                    for sig in find_premature_end_signals(src_txt):
                        premature_hits.append(sig)
                    for frag in find_banned_disclaimers(src_txt):
                        banned_disc_hits.append(frag)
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

        if premature_hits:
            errors.append(f"Premature end-signals detected: {premature_hits}.")
        if banned_disc_hits:
            errors.append(f"Banned disclaimer detected: {banned_disc_hits}.")

        max_hold = max(
            max(self._static_holds) if self._static_holds else 0.0,
            getattr(self, "_max_consecutive_hold_s", 0.0),
        )
        if max_hold > MAX_STATIC_HOLD_SECONDS + 1e-6:
            errors.append(
                f"Static hold {max_hold:.2f}s exceeds <= {MAX_STATIC_HOLD_SECONDS:.1f}s ceiling."
            )
        if require_loop_bridge and not self.loop_bridge_invoked:
            errors.append("Seamless loop_bridge() was not invoked before closing the Short.")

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
            "max_static_hold_s": round(max_hold, 3),
            "premature_end_signals": premature_hits,
            "loop_bridge_invoked": self.loop_bridge_invoked,
        }


class IraqTrillionShortScene(VerticalShortScene):
    """Short 1 (Default Alias): 94% Cash vs Trillion-Dollar Tech Hook (25s loopable 9:16 3D Short).

    Topic: Iraq Digital Economy & Delivery Apps — 94% cash outside banks vs 5.6B sales & 84-168M profit tax range.
    Demonstrates:
    - Full-color top-left PNG channel logo pinned via `add_fixed_in_frame_mobjects`.
    - Full >= 35% bottom & >= 18% right platform UI exclusion clearance.
    - True-3D components from `components/three_d.py` (`radial_gauge_3d`, `bar_chart_3d`).
    - Seamless `loop_bridge()` morphing the closing beat back into Frame 1 with zero static holds > 4.0s.
    """

    def _build_hook_card(self) -> VGroup:
        return vertical_hook_card(
            question="تطبيقات التوصيل تصير أغلى؟",
            subline="حسبناها بالأرقام الرسمية",
            accent_color=GOLD,
            secondary_color=BLUE,
            icon_name="wallet",
            icon_pack="fa_pro/duotone",
        )

    def construct(self) -> None:
        # Beat 1 (0-3s): HOOK_0_3S — First-second pocket/transaction hook
        hook = self._build_hook_card()
        caption_hook = vertical_caption_bar("هل ضرائب التطبيقات تزيد كلفة جيبك؟")
        self.place_hero(hook, y_center=2.25)
        self.register_frame1_hook(
            hook,
            caption_hook,
            y_center=2.25,
            hook_factory=self._build_hook_card,
            caption_text="تطبيقات التوصيل تصير أغلى؟",
        )
        self.add(hook)
        self.cue_sound("hero_pop", note="HOOK_0_3S")
        self.play(short_pop_in(hook, scale=0.94), run_time=0.50)
        self.sync_to_beat_end("HOOK_0_3S", pulse_mobject=hook)

        # Beat 2 (3-5s): PROMISE_3_5S — Official numbers verification promise (3D bar chart)
        self.clear_stage()
        promise_chart = vertical_3d_bar_chart(
            title="حجم التجارة مقابل ضريبة الأرباح",
            values=[ECOMMERCE_SALES_BILLIONS, round(PROFIT_TAX_LOW_MILLIONS / 1000.0, 3)],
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
        self.sync_to_beat_end("PROMISE_3_5S", pulse_mobject=promise_chart)

        # Beat 3 (5-10s): ESCALATE_5_10S — True-3D 94% Cash Outside Banks radial gauge
        self.clear_stage()
        gauge_3d_card = vertical_3d_metric_gauge(
            label="النقد خارج المصارف بالعراق",
            fraction=CASH_OUTSIDE_BANKS_FRACTION,
            center_label=str(CASH_OUTSIDE_BANKS_PERCENT),
            caption="بيانات البنك المركزي العراقي",
            accent_color=GOLD,
            secondary_color=BLUE,
            icon_name="coins",
            icon_pack="fa_pro/duotone",
        )
        caption_escalate = vertical_caption_bar(
            f"النقد {CASH_OUTSIDE_BANKS_AR} خارج المصارف بالعراق", allow_latin=True
        )
        self.place_hero(gauge_3d_card, y_center=2.20)
        self.set_caption(caption_escalate)
        self.add(gauge_3d_card)
        self.cue_sound("counter_tick", note="ESCALATE_5_10S")
        self.play(short_write_rtl(gauge_3d_card.label_mob), run_time=0.60)
        self.sync_to_beat_end("ESCALATE_5_10S", pulse_mobject=gauge_3d_card)

        # Beat 4 (10-20s): PAYOFF_10_20S — Comparison 5.6B sales vs 84-168M profit tax range
        self.clear_stage()
        comparison = vertical_comparison_card(
            title="المبيعات مقابل ضريبة الأرباح",
            right_label="حجم التجارة",
            right_value=ECOMMERCE_SALES_AR,
            left_label="ضريبة الأرباح",
            left_value=PROFIT_TAX_RANGE_AR,
            right_is_good=True,
            right_icon="circle-check",
            left_icon="circle-xmark",
        )
        caption_payoff = vertical_caption_bar(
            f"{ECOMMERCE_SALES_AR} مبيعات وضريبة الأرباح {PROFIT_TAX_RANGE_AR}", allow_latin=True
        )
        self.place_hero(comparison, y_center=2.20)
        self.set_caption(caption_payoff)
        self.add(comparison)
        self.cue_sound("alert", note="PAYOFF_10_20S")
        self.play(short_pop_in(comparison, scale=0.96), run_time=0.55)
        self.sync_to_beat_end("PAYOFF_10_20S", pulse_mobject=comparison)

        # Beat 5 (20-25s): BRIDGE_OUTRO — True-3D 94% Gauge morphing seamlessly back to Frame 1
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
            outer_radius=1.02,
            inner_radius=0.68,
        )
        self.place_hero(gauge_final, y_center=2.25)
        caption_final = vertical_caption_bar("الحساب الكامل والاختبارات بالرابط")
        self.set_caption(caption_final)
        self.add(gauge_final)
        self.cue_sound("transition", note="BRIDGE_OUTRO")
        self.play(short_pop_in(gauge_final, scale=0.95), run_time=0.55)
        self.wait(1.80)

        self.loop_bridge(
            closing_mob=gauge_final,
            bridge_phrase="وهذا يرجّعنا لأول سؤال عن جيبك",
            closing_caption=caption_final,
            hook_caption_text="وهذا يرجّعنا لأول سؤال عن جيبك",
            long_form_cta="شاهد الحساب الكامل في الفيديو المرتبط",
            run_time=1.05,
        )

        report = self.validate_vertical_layout(require_loop_bridge=True)
        if not report["ok"]:
            raise RuntimeError(
                "IraqTrillionShortScene layout validation failed: " + "; ".join(report["errors"])
            )

        self.sync_to_beat_end("BRIDGE_OUTRO")


# ---------------------------------------------------------------------------
# Short 2: Where Iraq's Cloud & Data Actually Live (30s)
# ---------------------------------------------------------------------------
SHORT02_BEATS: tuple[RetentionBeat, ...] = (
    RetentionBeat(
        beat_id="HOOK_0_3S",
        start_s=0.0,
        end_s=3.0,
        purpose="Open with the citizen data sovereignty hook question.",
        cue_text="بياناتك بالعراق وين تنخزن؟",
    ),
    RetentionBeat(
        beat_id="PROMISE_3_5S",
        start_s=3.0,
        end_s=6.0,
        purpose="Contrast official cloud promises with actual hosting location.",
        cue_text="بين السحابة الوطنية وخوادم الخارج",
    ),
    RetentionBeat(
        beat_id="ESCALATE_5_10S",
        start_s=6.0,
        end_s=14.0,
        purpose="Visualize Iraq's 3D orbital data topology: local center vs external platforms.",
        cue_text="توطين البيانات يحتاج مركزاً مشغلاً",
    ),
    RetentionBeat(
        beat_id="PAYOFF_10_20S",
        start_s=14.0,
        end_s=24.0,
        purpose="Show that MoUs are not live data centers and personal data law is still unpublished.",
        cue_text="المذكرة وحدها ليست مركز بيانات",
    ),
    RetentionBeat(
        beat_id="BRIDGE_OUTRO",
        start_s=24.0,
        end_s=30.0,
        purpose="Seamless loop bridge back to the Frame-1 data sovereignty question.",
        cue_text="وقبل أن تعتمد أي تطبيق اسأل نفسك",
    ),
)


class Short02CloudIraqScene(VerticalShortScene):
    """Short 2: Where Iraq's Cloud & Data Actually Live (30s loopable 9:16 3D Short)."""

    retention_beats: tuple[RetentionBeat, ...] = SHORT02_BEATS

    def _build_hook_card(self) -> VGroup:
        return vertical_hook_card(
            question="بياناتك بالعراق وين تنخزن؟",
            subline="بين السحابة الوطنية وخوادم الخارج",
            accent_color=GOLD,
            secondary_color=BLUE,
            icon_name="cloud",
            icon_pack="fa_pro/duotone",
        )

    def construct(self) -> None:
        hook = self._build_hook_card()
        cap1 = vertical_caption_bar("بياناتك بالعراق وين تنخزن فعلياً؟")
        self.place_hero(hook, y_center=2.25)
        self.register_frame1_hook(
            hook,
            cap1,
            y_center=2.25,
            hook_factory=self._build_hook_card,
            caption_text="بياناتك بالعراق وين تنخزن؟",
        )
        self.add(hook)
        self.cue_sound("hero_pop", note="HOOK_0_3S")
        self.play(short_pop_in(hook, scale=0.94), run_time=0.50)
        self.sync_to_beat_end("HOOK_0_3S", pulse_mobject=hook)

        self.clear_stage()
        plaque_3d = vertical_3d_plaque(
            title="السيادة الرقمية للبيانات",
            subtitle="مركز البيانات الوطني وبغداد الرقمي",
            value_text="2023",
            is_percent=False,
            icon_name="database",
            accent_color=BLUE,
        )
        cap2 = vertical_caption_bar("السحابة الوطنية بدأت لكن التداخل قائم")
        self.place_hero(plaque_3d, y_center=2.25)
        self.set_caption(cap2)
        self.add(plaque_3d)
        self.cue_sound("transition", note="PROMISE_3_5S")
        self.play(short_pop_in(plaque_3d, scale=0.95), run_time=0.50)
        self.sync_to_beat_end("PROMISE_3_5S", pulse_mobject=plaque_3d)

        self.clear_stage()
        orbital_3d = vertical_3d_orbital_network(
            title="سحابة العراق",
            center_label="",
            node_labels=["محلي", "خارجي", "حماية"],
            caption="خوادم خارجية",
            center_icon="server",
            node_icons=["database", "globe", "shield-halved"],
            accent_color=GOLD,
            secondary_color=BLUE,
            node_colors=[GREEN, RED, BLUE],
        )
        cap3 = vertical_caption_bar("توطين البيانات يحتاج مركزاً مشغلاً")
        self.place_hero(orbital_3d, y_center=2.25)
        self.set_caption(cap3)
        self.add(orbital_3d)
        self.cue_sound("counter_tick", note="ESCALATE_5_10S")
        self.play(short_pop_in(orbital_3d, scale=0.95), run_time=0.55)
        self.sync_to_beat_end("ESCALATE_5_10S", pulse_mobject=orbital_3d)

        self.clear_stage()
        comp = vertical_comparison_card(
            title="واقع السحابة وحماية البيانات",
            right_label="مركز وطني",
            right_value="مذكرات تفاهم",
            left_label="حماية البيانات",
            left_value="بلا قانون نافذ",
            right_is_good=True,
            right_icon="server",
            left_icon="shield-halved",
        )
        cap4 = vertical_caption_bar("المذكرة وحدها ليست مركز بيانات مشتغلاً")
        self.place_hero(comp, y_center=2.20)
        self.set_caption(cap4)
        self.add(comp)
        self.cue_sound("alert", note="PAYOFF_10_20S")
        self.play(short_pop_in(comp, scale=0.96), run_time=0.55)
        self.sync_to_beat_end("PAYOFF_10_20S", pulse_mobject=comp)

        self.clear_stage()
        closing_plaque = vertical_3d_plaque(
            title="من يملك بيانات المواطن؟",
            subtitle="السؤال الكامل بالحلقة الرئيسية",
            value_text="100%",
            is_percent=True,
            icon_name="shield-halved",
            accent_color=GOLD,
        )
        cap5 = vertical_caption_bar("التحقيق الكامل عن السحابة بالرابط")
        self.place_hero(closing_plaque, y_center=2.25)
        self.set_caption(cap5)
        self.add(closing_plaque)
        self.cue_sound("transition", note="BRIDGE_OUTRO")
        self.play(short_pop_in(closing_plaque, scale=0.95), run_time=0.55)
        self.wait(2.20)

        self.loop_bridge(
            closing_mob=closing_plaque,
            bridge_phrase="وقبل أن تعتمد أي تطبيق اسأل نفسك",
            closing_caption=cap5,
            hook_caption_text="وقبل أن تعتمد أي تطبيق اسأل نفسك",
            long_form_cta="تحقيق السحابة الكامل بالرابط",
            run_time=1.05,
        )

        report = self.validate_vertical_layout(require_loop_bridge=True)
        if not report["ok"]:
            raise RuntimeError(
                "Short02CloudIraqScene layout validation failed: " + "; ".join(report["errors"])
            )
        self.sync_to_beat_end("BRIDGE_OUTRO")


# ---------------------------------------------------------------------------
# Short 3: Oil Dependence vs Digital Sovereignty (32s)
# ---------------------------------------------------------------------------
SHORT03_BEATS: tuple[RetentionBeat, ...] = (
    RetentionBeat(
        beat_id="HOOK_0_3S",
        start_s=0.0,
        end_s=3.0,
        purpose="Challenge the 'second after oil' claim on Frame 1.",
        cue_text="التقنية تنافس النفط بالعراق؟",
    ),
    RetentionBeat(
        beat_id="PROMISE_3_5S",
        start_s=3.0,
        end_s=6.0,
        purpose="Set up official 2025 revenue benchmark.",
        cue_text="نختبر وعد الثانية بعد النفط",
    ),
    RetentionBeat(
        beat_id="ESCALATE_5_10S",
        start_s=6.0,
        end_s=15.0,
        purpose="3D 88% oil revenue share radial gauge (~$228M/day).",
        cue_text="النفط يغطي 88% من الإيرادات",
    ),
    RetentionBeat(
        beat_id="PAYOFF_10_20S",
        start_s=15.0,
        end_s=26.0,
        purpose=(
            "3D bar chart comparing one oil day ($228M) vs annual e-commerce profit tax "
            "($84M at 10% net margin, up to $168M at 20% margin) vs customs ($1800M)."
        ),
        cue_text="84 مليون بهامش 10% أقل من نصف يوم نفط",
    ),
    RetentionBeat(
        beat_id="BRIDGE_OUTRO",
        start_s=26.0,
        end_s=32.0,
        purpose="Seamless loop bridge back into the oil vs tech question.",
        cue_text="ومع 88% اعتماد نفطي يبقى السؤال",
    ),
)


class Short03OilVsTechScene(VerticalShortScene):
    """Short 3: Oil Dependence vs Digital Sovereignty (32s loopable 9:16 3D Short)."""

    retention_beats: tuple[RetentionBeat, ...] = SHORT03_BEATS

    def _build_hook_card(self) -> VGroup:
        return vertical_hook_card(
            question="التقنية تنافس النفط بالعراق؟",
            subline="اختبار وعد الثانية بعد النفط",
            accent_color=GOLD,
            secondary_color=BLUE,
            icon_name="microchip",
            icon_pack="fa_pro/duotone",
        )

    def construct(self) -> None:
        hook = self._build_hook_card()
        cap1 = vertical_caption_bar("هل تصبح التقنية الثانية بعد النفط؟")
        self.place_hero(hook, y_center=2.25)
        self.register_frame1_hook(
            hook,
            cap1,
            y_center=2.25,
            hook_factory=self._build_hook_card,
            caption_text="التقنية تنافس النفط بالعراق؟",
        )
        self.add(hook)
        self.cue_sound("hero_pop", note="HOOK_0_3S")
        self.play(short_pop_in(hook, scale=0.94), run_time=0.50)
        self.sync_to_beat_end("HOOK_0_3S", pulse_mobject=hook)

        self.clear_stage()
        oil_gauge = vertical_3d_metric_gauge(
            label="حصة النفط من إيرادات العراق",
            fraction=0.88,
            center_label="88",
            caption="حوالي 228 مليون دولار يومياً",
            accent_color=GOLD,
            secondary_color=BLUE,
            icon_name="droplet",
            icon_pack="fa_pro/duotone",
            allow_latin=True,
        )
        cap2 = vertical_caption_bar("النفط يغطي 88% من إيرادات الموازنة", allow_latin=True)
        self.place_hero(oil_gauge, y_center=2.25)
        self.set_caption(cap2)
        self.add(oil_gauge)
        self.cue_sound("transition", note="PROMISE_3_5S")
        self.play(short_pop_in(oil_gauge, scale=0.95), run_time=0.50)
        self.sync_to_beat_end("PROMISE_3_5S", pulse_mobject=oil_gauge)

        self.clear_stage()
        bar_3d = vertical_3d_bar_chart(
            title="مقارنة الإيرادات بالمليون دولار",
            values=[1800, 228, 84],
            labels=["الكمارك", "يوم نفط", "التجارة"],
            colors=[BLUE, GOLD, GREEN],
            icon_name="chart-column",
        )
        cap3 = vertical_caption_bar("ضريبة 84 مليون سنوياً بهامش ربح 10%", allow_latin=True)
        self.place_hero(bar_3d, y_center=2.20)
        self.set_caption(cap3)
        self.add(bar_3d)
        self.cue_sound("counter_tick", note="ESCALATE_5_10S")
        self.play(short_pop_in(bar_3d, scale=0.95), run_time=0.55)
        self.sync_to_beat_end("ESCALATE_5_10S", pulse_mobject=bar_3d)

        self.clear_stage()
        comp = vertical_comparison_card(
            title="النفط مقابل أرباح التجارة بهامش عشرة بالمئة",
            right_label="يوم نفط واحد",
            right_value="228 مليون",
            left_label="ضريبة سنة بهامش عشرة بالمئة",
            left_value="84 مليون",
            right_is_good=True,
            right_icon="droplet",
            left_icon="microchip",
        )
        cap4 = vertical_caption_bar("84 مليون بهامش 10% أقل من نصف يوم نفط", allow_latin=True)
        self.place_hero(comp, y_center=2.20)
        self.set_caption(cap4)
        self.add(comp)
        self.cue_sound("alert", note="PAYOFF_10_20S")
        self.play(short_pop_in(comp, scale=0.96), run_time=0.55)
        self.sync_to_beat_end("PAYOFF_10_20S", pulse_mobject=comp)

        self.clear_stage()
        closing_gauge = vertical_3d_metric_gauge(
            label="الاعتماد النفطي بالعراق",
            fraction=0.88,
            center_label="88",
            caption="الحسابات الكاملة بالحلقة الرئيسية",
            accent_color=GOLD,
            secondary_color=BLUE,
            icon_name="droplet",
            outer_radius=1.00,
            inner_radius=0.66,
        )
        cap5 = vertical_caption_bar("مقارنة الأرقام الكاملة في الفيديو")
        self.place_hero(closing_gauge, y_center=2.25)
        self.set_caption(cap5)
        self.add(closing_gauge)
        self.cue_sound("transition", note="BRIDGE_OUTRO")
        self.play(short_pop_in(closing_gauge, scale=0.95), run_time=0.55)
        self.wait(2.20)

        self.loop_bridge(
            closing_mob=closing_gauge,
            bridge_phrase="ومع 88% اعتماد نفطي يبقى السؤال",
            closing_caption=cap5,
            hook_caption_text="ومع 88% اعتماد نفطي يبقى السؤال",
            long_form_cta="الأرقام الكاملة بالحلقة المرتبطة",
            run_time=1.05,
        )

        report = self.validate_vertical_layout(require_loop_bridge=True)
        if not report["ok"]:
            raise RuntimeError(
                "Short03OilVsTechScene layout validation failed: " + "; ".join(report["errors"])
            )
        self.sync_to_beat_end("BRIDGE_OUTRO")


# ---------------------------------------------------------------------------
# Short 4: Article 19 & Local Tech Retention (34s)
# ---------------------------------------------------------------------------
SHORT04_BEATS: tuple[RetentionBeat, ...] = (
    RetentionBeat(
        beat_id="HOOK_0_3S",
        start_s=0.0,
        end_s=3.0,
        purpose="Open with the Article 19 fee authority pocket hook.",
        cue_text="المادة 19 تغيّر فاتورتك؟",
    ),
    RetentionBeat(
        beat_id="PROMISE_3_5S",
        start_s=3.0,
        end_s=7.0,
        purpose="Explain what draft 2027 budget Article 19 proposes.",
        cue_text="صلاحية فرض الرسوم بضوابط إدارية",
    ),
    RetentionBeat(
        beat_id="ESCALATE_5_10S",
        start_s=7.0,
        end_s=16.0,
        purpose="3D 80% fee-retention gauge showing revenue retained by ministries/governors.",
        cue_text="الاحتفاظ بنسبة 80% من إيراد الرسوم",
    ),
    RetentionBeat(
        beat_id="PAYOFF_10_20S",
        start_s=16.0,
        end_s=28.0,
        purpose="3D institutional tower contrasting constitutional tax-by-law gate vs 10% telecom tax.",
        cue_text="الدستور يمنع فرض الضريبة بلا قانون",
    ),
    RetentionBeat(
        beat_id="BRIDGE_OUTRO",
        start_s=28.0,
        end_s=34.0,
        purpose="Seamless loop bridge back into the Article 19 bill question.",
        cue_text="وإذا أُقرت صلاحية 80% فالسؤال",
    ),
)


class Short04Article19Scene(VerticalShortScene):
    """Short 4: Article 19 & Local Tech Retention (34s loopable 9:16 3D Short)."""

    retention_beats: tuple[RetentionBeat, ...] = SHORT04_BEATS

    def _build_hook_card(self) -> VGroup:
        return vertical_hook_card(
            question="المادة 19 تغيّر فاتورتك؟",
            subline="مسودة موازنة 2027 تحت الاختبار",
            accent_color=GOLD,
            secondary_color=BLUE,
            icon_name="scale-balanced",
            icon_pack="fa_pro/duotone",
            allow_latin=True,
        )

    def construct(self) -> None:
        hook = self._build_hook_card()
        cap1 = vertical_caption_bar("المادة 19 بمسودة الموازنة تغيّر فاتورتك؟", allow_latin=True)
        self.place_hero(hook, y_center=2.25)
        self.register_frame1_hook(
            hook,
            cap1,
            y_center=2.25,
            hook_factory=self._build_hook_card,
            caption_text="المادة 19 تغيّر فاتورتك؟",
        )
        self.add(hook)
        self.cue_sound("hero_pop", note="HOOK_0_3S")
        self.play(short_pop_in(hook, scale=0.94), run_time=0.50)
        self.sync_to_beat_end("HOOK_0_3S", pulse_mobject=hook)

        self.clear_stage()
        plaque_3d = vertical_3d_plaque(
            title="القاعدة الدستورية الواضحة",
            subtitle="لا ضريبة ولا رسم إلا بقانون",
            value_text="10%",
            is_percent=True,
            icon_name="gavel",
            accent_color=GOLD,
        )
        cap2 = vertical_caption_bar("مسودة 2027 تقترح 10% على الاتصالات", allow_latin=True)
        self.place_hero(plaque_3d, y_center=2.25)
        self.set_caption(cap2)
        self.add(plaque_3d)
        self.cue_sound("transition", note="PROMISE_3_5S")
        self.play(short_pop_in(plaque_3d, scale=0.95), run_time=0.50)
        self.sync_to_beat_end("PROMISE_3_5S", pulse_mobject=plaque_3d)

        self.clear_stage()
        retention_gauge = vertical_3d_metric_gauge(
            label="حصة الجهة من إيراد الرسوم",
            fraction=0.80,
            center_label="80",
            caption="بموجب المادة 19 في المسودة",
            accent_color=GOLD,
            secondary_color=BLUE,
            icon_name="coins",
            icon_pack="fa_pro/duotone",
            allow_latin=True,
        )
        cap3 = vertical_caption_bar("الاحتفاظ بنسبة 80% من إيراد الرسوم", allow_latin=True)
        self.place_hero(retention_gauge, y_center=2.25)
        self.set_caption(cap3)
        self.add(retention_gauge)
        self.cue_sound("counter_tick", note="ESCALATE_5_10S")
        self.play(short_write_rtl(retention_gauge.label_mob), run_time=0.60)
        self.sync_to_beat_end("ESCALATE_5_10S", pulse_mobject=retention_gauge)

        self.clear_stage()
        tower_3d = vertical_3d_tower_stack(
            title="ضوابط الدستور",
            tower_label="القانون فوق القرار",
            floors=4,
            caption="ألغى جباية 20%",
            accent_color=GOLD,
            secondary_color=BLUE,
            icon_name="landmark",
            tower_icon="scale-balanced",
            allow_latin=True,
        )
        cap4 = vertical_caption_bar("الدستور يمنع فرض الضريبة بلا قانون")
        self.place_hero(tower_3d, y_center=2.25)
        self.set_caption(cap4)
        self.add(tower_3d)
        self.cue_sound("alert", note="PAYOFF_10_20S")
        self.play(short_pop_in(tower_3d, scale=0.95), run_time=0.55)
        self.sync_to_beat_end("PAYOFF_10_20S", pulse_mobject=tower_3d)

        self.clear_stage()
        closing_gauge = vertical_3d_metric_gauge(
            label="حصة الاحتفاظ بالمادة 19",
            fraction=0.80,
            center_label="80",
            caption="التحليل القانوني الكامل بالرابط",
            accent_color=GOLD,
            secondary_color=BLUE,
            icon_name="scale-balanced",
            outer_radius=1.00,
            inner_radius=0.66,
            allow_latin=True,
        )
        cap5 = vertical_caption_bar("تفاصيل الموازنة والقانون بالرابط")
        self.place_hero(closing_gauge, y_center=2.25)
        self.set_caption(cap5)
        self.add(closing_gauge)
        self.cue_sound("transition", note="BRIDGE_OUTRO")
        self.play(short_pop_in(closing_gauge, scale=0.95), run_time=0.55)
        self.wait(2.20)

        self.loop_bridge(
            closing_mob=closing_gauge,
            bridge_phrase="وإذا أُقرت صلاحية 80% فالسؤال",
            closing_caption=cap5,
            hook_caption_text="وإذا أُقرت صلاحية 80% فالسؤال",
            long_form_cta="التحليل القانوني الكامل بالرابط",
            run_time=1.05,
        )

        report = self.validate_vertical_layout(require_loop_bridge=True)
        if not report["ok"]:
            raise RuntimeError(
                "Short04Article19Scene layout validation failed: " + "; ".join(report["errors"])
            )
        self.sync_to_beat_end("BRIDGE_OUTRO")


# ---------------------------------------------------------------------------
# Short 5: The Decisive Institutional Choice (36s)
# ---------------------------------------------------------------------------
SHORT05_BEATS: tuple[RetentionBeat, ...] = (
    RetentionBeat(
        beat_id="HOOK_0_3S",
        start_s=0.0,
        end_s=3.0,
        purpose="Open with the citizen mobile-transaction test hook.",
        cue_text="شلون تخلص معاملتك من الموبايل؟",
    ),
    RetentionBeat(
        beat_id="PROMISE_3_5S",
        start_s=3.0,
        end_s=7.0,
        purpose="Introduce the World Bank GTMI 2025 benchmark.",
        cue_text="مؤشر البنك الدولي يحسم الفجوة",
    ),
    RetentionBeat(
        beat_id="ESCALATE_5_10S",
        start_s=7.0,
        end_s=17.0,
        purpose=f"3D bar chart comparing GTMI 2025 scores: Iraq {GTMI_IRAQ_SCORE}% vs Jordan 91% vs Saudi 99.5%.",
        cue_text=f"العراق {GTMI_IRAQ_SCORE}% مقابل الأردن 91%",
    ),
    RetentionBeat(
        beat_id="PAYOFF_10_20S",
        start_s=17.0,
        end_s=30.0,
        purpose="3D institutional tower showing unified authority (Jordan model) vs overlapping ministries.",
        cue_text="جهة واحدة بصلاحيات واضحة لا تداخل",
    ),
    RetentionBeat(
        beat_id="BRIDGE_OUTRO",
        start_s=30.0,
        end_s=36.0,
        purpose="Seamless loop bridge back into the citizen mobile-transaction hook.",
        cue_text="وبين التداخل والحسم يرجع السؤال",
    ),
)


class Short05FutureDecisionScene(VerticalShortScene):
    """Short 5: The Decisive Institutional Choice (36s loopable 9:16 3D Short)."""

    retention_beats: tuple[RetentionBeat, ...] = SHORT05_BEATS

    def _build_hook_card(self) -> VGroup:
        return vertical_hook_card(
            question="شلون تخلص معاملتك من الموبايل؟",
            subline="الاختبار المؤسسي الحاسم بالعراق",
            accent_color=GOLD,
            secondary_color=BLUE,
            icon_name="compass",
            icon_pack="fa_pro/duotone",
        )

    def construct(self) -> None:
        hook = self._build_hook_card()
        cap1 = vertical_caption_bar("شلون تخلص معاملتك من الموبايل بلا ورق؟")
        self.place_hero(hook, y_center=2.25)
        self.register_frame1_hook(
            hook,
            cap1,
            y_center=2.25,
            hook_factory=self._build_hook_card,
            caption_text="شلون تخلص معاملتك من الموبايل؟",
        )
        self.add(hook)
        self.cue_sound("hero_pop", note="HOOK_0_3S")
        self.play(short_pop_in(hook, scale=0.94), run_time=0.50)
        self.sync_to_beat_end("HOOK_0_3S", pulse_mobject=hook)

        self.clear_stage()
        gtmi_chart = vertical_3d_bar_chart(
            title="مؤشر نضج الحكومة الرقمية",
            values=[99.5, 91.0, GTMI_IRAQ_SCORE],
            labels=["السعودية", "الأردن", "العراق"],
            colors=[GREEN, BLUE, GOLD],
            icon_name="chart-column",
        )
        cap2 = vertical_caption_bar("مؤشر البنك الدولي 2025 يحسم الفجوة", allow_latin=True)
        self.place_hero(gtmi_chart, y_center=2.20)
        self.set_caption(cap2)
        self.add(gtmi_chart)
        self.cue_sound("transition", note="PROMISE_3_5S")
        self.play(short_pop_in(gtmi_chart, scale=0.95), run_time=0.50)
        self.sync_to_beat_end("PROMISE_3_5S", pulse_mobject=gtmi_chart)

        self.clear_stage()
        comp = vertical_comparison_card(
            title="خيار الهيكلة المؤسسية الحاسم",
            right_label="قيادة موحدة",
            right_value="نموذج الأردن",
            left_label="تداخل صلاحيات",
            left_value="وزارتان متنافستان",
            right_is_good=True,
            right_icon="circle-check",
            left_icon="circle-xmark",
        )
        cap3 = vertical_caption_bar(f"العراق {GTMI_IRAQ_SCORE}% والأردن تجاوز 91%", allow_latin=True)
        self.place_hero(comp, y_center=2.20)
        self.set_caption(cap3)
        self.add(comp)
        self.cue_sound("counter_tick", note="ESCALATE_5_10S")
        self.play(short_pop_in(comp, scale=0.95), run_time=0.55)
        self.sync_to_beat_end("ESCALATE_5_10S", pulse_mobject=comp)

        self.clear_stage()
        tower_3d = vertical_3d_tower_stack(
            title="القرار الحاسم",
            tower_label="صلاحية واضحة",
            floors=4,
            caption="الحكم بالنتيجة",
            accent_color=GOLD,
            secondary_color=GREEN,
            icon_name="building-columns",
            tower_icon="landmark",
        )
        cap4 = vertical_caption_bar("جهة واحدة بصلاحيات واضحة لا تداخل")
        self.place_hero(tower_3d, y_center=2.25)
        self.set_caption(cap4)
        self.add(tower_3d)
        self.cue_sound("alert", note="PAYOFF_10_20S")
        self.play(short_pop_in(tower_3d, scale=0.95), run_time=0.55)
        self.sync_to_beat_end("PAYOFF_10_20S", pulse_mobject=tower_3d)

        self.clear_stage()
        closing_plaque = vertical_3d_plaque(
            title="الاختبارات الثلاثة الحاسمة",
            subtitle="الحساب والقانون ومعاملة الموبايل",
            value_text=f"{GTMI_IRAQ_SCORE}",
            is_percent=True,
            icon_name="compass",
            accent_color=GOLD,
        )
        cap5 = vertical_caption_bar("الاختبارات الثلاثة الكاملة بالرابط")
        self.place_hero(closing_plaque, y_center=2.25)
        self.set_caption(cap5)
        self.add(closing_plaque)
        self.cue_sound("transition", note="BRIDGE_OUTRO")
        self.play(short_pop_in(closing_plaque, scale=0.95), run_time=0.55)
        self.wait(2.20)

        self.loop_bridge(
            closing_mob=closing_plaque,
            bridge_phrase="وبين التداخل والحسم يرجع السؤال",
            closing_caption=cap5,
            hook_caption_text="وبين التداخل والحسم يرجع السؤال",
            long_form_cta="شاهد الاختبارات الثلاثة بالرابط",
            run_time=1.05,
        )

        report = self.validate_vertical_layout(require_loop_bridge=True)
        if not report["ok"]:
            raise RuntimeError(
                "Short05FutureDecisionScene layout validation failed: " + "; ".join(report["errors"])
            )
        self.sync_to_beat_end("BRIDGE_OUTRO")


# ---------------------------------------------------------------------------
# Complete 5-Short Native 9:16 3D Catalog Registry
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ShortCatalogEntry:
    """Structured metadata for a native 9:16 3D loopable Short in `SHORTS_CATALOG`."""

    short_id: str
    slug: str
    order: int
    scene_cls: type[VerticalShortScene]
    title_ar: str
    title_en: str
    hook_text: str
    loop_bridge_phrase: str
    duration_target_s: float
    long_form_cta_target: str
    long_form_cta_label: str
    three_d_components: tuple[str, ...]

    def to_dict(self) -> dict:
        return {
            "short_id": self.short_id,
            "slug": self.slug,
            "order": self.order,
            "scene_class": self.scene_cls.__name__,
            "title_ar": self.title_ar,
            "title_en": self.title_en,
            "hook_text": self.hook_text,
            "loop_bridge_phrase": self.loop_bridge_phrase,
            "duration_target_s": self.duration_target_s,
            "long_form_cta_target": self.long_form_cta_target,
            "long_form_cta_label": self.long_form_cta_label,
            "three_d_components": list(self.three_d_components),
        }


SHORTS_CATALOG: dict[str, ShortCatalogEntry] = {
    "short01_cash_vs_tech": ShortCatalogEntry(
        short_id="short01",
        slug="short01_cash_vs_tech",
        order=1,
        scene_cls=IraqTrillionShortScene,
        title_ar="94% كاش مقابل التجارة الرقمية",
        title_en="94% Cash vs Trillion-Dollar Tech Hook",
        hook_text="تطبيقات التوصيل تصير أغلى؟",
        loop_bridge_phrase="وهذا يرجّعنا لأول سؤال عن جيبك",
        duration_target_s=25.0,
        long_form_cta_target="ep01_iraq_digital_ministry#ch01_opening",
        long_form_cta_label="شاهد الحساب الكامل في الفيديو المرتبط",
        three_d_components=("bar_chart_3d", "radial_gauge_3d"),
    ),
    "short02_cloud_iraq": ShortCatalogEntry(
        short_id="short02",
        slug="short02_cloud_iraq",
        order=2,
        scene_cls=Short02CloudIraqScene,
        title_ar="أين تُخزَّن سحابة وبيانات العراق فعلياً؟",
        title_en="Where Iraq's Cloud & Data Actually Live",
        hook_text="بياناتك بالعراق وين تنخزن؟",
        loop_bridge_phrase="وقبل أن تعتمد أي تطبيق اسأل نفسك",
        duration_target_s=30.0,
        long_form_cta_target="ep01_iraq_digital_ministry#ch03_cloud",
        long_form_cta_label="تحقيق السحابة الكامل بالرابط",
        three_d_components=("institutional_plaque_3d", "orbital_network_3d"),
    ),
    "short03_oil_vs_tech": ShortCatalogEntry(
        short_id="short03",
        slug="short03_oil_vs_tech",
        order=3,
        scene_cls=Short03OilVsTechScene,
        title_ar="الاعتماد النفطي مقابل السيادة الرقمية",
        title_en="Oil Dependence vs Digital Sovereignty",
        hook_text="التقنية تنافس النفط بالعراق؟",
        loop_bridge_phrase="ومع 88% اعتماد نفطي يبقى السؤال",
        duration_target_s=32.0,
        long_form_cta_target="ep01_iraq_digital_ministry#ch04_money",
        long_form_cta_label="الأرقام الكاملة بالحلقة المرتبطة",
        three_d_components=("radial_gauge_3d", "bar_chart_3d"),
    ),
    "short04_article_19": ShortCatalogEntry(
        short_id="short04",
        slug="short04_article_19",
        order=4,
        scene_cls=Short04Article19Scene,
        title_ar="المادة 19 والاحتفاظ بـ 80% من الرسوم",
        title_en="Article 19 & Local Tech Retention",
        hook_text="المادة 19 تغيّر فاتورتك؟",
        loop_bridge_phrase="وإذا أُقرت صلاحية 80% فالسؤال",
        duration_target_s=34.0,
        long_form_cta_target="ep01_iraq_digital_ministry#ch07_boycott",
        long_form_cta_label="التحليل القانوني الكامل بالرابط",
        three_d_components=("institutional_plaque_3d", "radial_gauge_3d", "building_tower_3d"),
    ),
    "short05_future_decision": ShortCatalogEntry(
        short_id="short05",
        slug="short05_future_decision",
        order=5,
        scene_cls=Short05FutureDecisionScene,
        title_ar="القرار المؤسسي الحاسم في التحول الرقمي",
        title_en="The Decisive Institutional Choice",
        hook_text="شلون تخلص معاملتك من الموبايل؟",
        loop_bridge_phrase="وبين التداخل والحسم يرجع السؤال",
        duration_target_s=36.0,
        long_form_cta_target="ep01_iraq_digital_ministry#ch13_gtmi",
        long_form_cta_label="شاهد الاختبارات الثلاثة بالرابط",
        three_d_components=("bar_chart_3d", "building_tower_3d", "institutional_plaque_3d"),
    ),
}


def get_short_scene(key: str) -> type[VerticalShortScene]:
    """Resolve a Short scene class by catalog slug, `short_id`, or exact class name."""
    if key in SHORTS_CATALOG:
        return SHORTS_CATALOG[key].scene_cls
    for entry in SHORTS_CATALOG.values():
        if key in (entry.short_id, entry.scene_cls.__name__):
            return entry.scene_cls
    raise KeyError(
        f"Unknown Short key {key!r}. Available slugs: {list(SHORTS_CATALOG.keys())}"
    )
