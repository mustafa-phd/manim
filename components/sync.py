"""Unified chapter synchronisation, SFX timeline hooks, SMPTE layout lint,
and shared shot runner for the 14-chapter institutional Arabic Manim pipeline.

`SyncedChapterScene` unifies:
- `WordCuedScene` word-cue protocol (`at()`, `dur()`, `init_cues()`, `load_cue_times()`)
  with frame-accurate `dt = 1 / config.frame_rate` alignment (30fps preview & 4K60 master)
- `SyncedScene` absolute timeline protocol (`frame`, `now`, `sync_to()`, `play_until()`)
- Shot-cue dictionary protocol (`self.cue_times` for `show()` / `cine()` chapters)
- Institutional SFX timeline hooks (`cue_sound()`, `export_sfx_timeline()`) compatible
  with `audio_master.py` and `template/scripts/finalize.py`
- Non-intrusive 80% SMPTE safe-bounds layout lint (`lint_frame_bounds()`)
- Shared chapter runner (`run_chapter_shots()`) with transition SFX and zero mobject leaks
"""
import json
import logging
from pathlib import Path

from manim import ImageMobject, config

from components.layout import REPO_ROOT, WordCuedScene

try:
    from audio_master import BUILD_DIR, SFX_DIR, SFX_PRESETS
except ImportError:  # pragma: no cover - defensive fallback
    BUILD_DIR = REPO_ROOT / "build"
    SFX_DIR = REPO_ROOT / "audio" / "sfx"
    SFX_PRESETS = {
        "transition": {"file": "whoosh_soft.wav", "gain_db": -18.0},
        "hero_pop": {"file": "pop_subtle.wav", "gain_db": -16.0},
        "counter_tick": {"file": "tick_clean.wav", "gain_db": -22.0},
        "alert": {"file": "chime_low.wav", "gain_db": -15.0},
    }

logger = logging.getLogger(__name__)

# 80% SMPTE title-safe bounds on 16:9 Manim frame (14.22 x 8.0)
SMPTE_SAFE_BOUNDS = (-6.4, 6.4, -3.6, 3.6)


def _parse_asr_payload(raw_data):
    """Parse ASR JSON mapping into {cue_key: float_start_seconds}."""
    parsed = {}
    if not isinstance(raw_data, dict):
        return parsed
    for key, val in raw_data.items():
        if isinstance(val, dict) and "start" in val:
            parsed[key] = float(val["start"])
        elif isinstance(val, (int, float)):
            parsed[key] = float(val)
    return parsed


def load_cue_times(asr_filename="", word_cues=(), build_dir=None, chapter_id=None):
    """Load ASR word timestamps from `build/<asr_filename>` (or `<build_dir>`),
    falling back cleanly to provisional `word_cues` tuples or silent preview.

    Returns `(cue_times_dict, source_str)` where `source_str` is one of:
    - `"asr"`: loaded from an ASR JSON file
    - `"provisional"`: derived from provisional `word_cues` tuples
    - `"silent_preview"`: no ASR file and no provisional `word_cues`
    """
    filenames = []
    if chapter_id:
        ch_fname = f"cues-{chapter_id}-asr.json"
        filenames.append(ch_fname)
    if asr_filename and asr_filename not in filenames:
        filenames.append(asr_filename)

    candidates = []
    for fname in filenames:
        if build_dir is not None:
            bdir = Path(build_dir)
            candidates.append(bdir / "build" / fname)
            candidates.append(bdir / fname)
        candidates.append(REPO_ROOT / "build" / fname)
        candidates.append(REPO_ROOT / fname)

    seen = set()
    for asr_path in candidates:
        resolved = str(asr_path)
        if resolved in seen:
            continue
        seen.add(resolved)
        if asr_path.exists() and asr_path.is_file():
            raw = json.loads(asr_path.read_text(encoding="utf-8"))
            return _parse_asr_payload(raw), "asr"

    if word_cues:
        return {k: float(t) for k, _w, t in word_cues}, "provisional"
    return {}, "silent_preview"


class SyncedChapterScene(WordCuedScene):
    """Canonical base class for all 14 chapter animation drivers (`Chapter01`..`Chapter14`).

    Subclasses `WordCuedScene` (and therefore `manim.Scene`) so all existing
    `WordCuedScene` callers and `SyncedScene` protocol expectations work seamlessly.
    """

    animate_mode = True
    opening_mode = False
    chapter_id = ""
    asr_file = ""
    word_cues = []
    SHOTS = ()
    build_dir = None

    # SyncedScene protocol attributes
    t0 = 0.0
    audio_duration = None
    tolerance_frames = 2

    # Non-intrusive SMPTE safe-bounds lint & SFX timeline defaults
    lint_bounds = SMPTE_SAFE_BOUNDS
    lint_enabled = True
    export_sfx_on_teardown = False
    sfx_timeline_path = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._init_sync_state()

    def _init_sync_state(self):
        self.cue_times = {}
        self.cue_source = "silent_preview"
        self._ordered = []
        self._sfx_events = []
        self._layout_violations = []
        self._late_cues = []

    def _ensure_sync_state(self):
        if not hasattr(self, "_sfx_events"):
            self._init_sync_state()

    def setup(self):
        super().setup()
        self._init_sync_state()

    # ------------------------------------------------------------------
    # Frame-accurate timing properties & SyncedScene protocol
    # ------------------------------------------------------------------

    @property
    def frame(self):
        """Duration of a single frame in seconds (`1 / config.frame_rate`)."""
        return 1.0 / float(config.frame_rate)

    @property
    def dt(self):
        """Alias for `self.frame` (`1 / config.frame_rate`)."""
        return self.frame

    @property
    def now(self):
        """Current time on the global narration timeline."""
        return float(self.t0) + float(self.time)

    def sync_to(self, target_time):
        """Hold the current frame until absolute timeline time `target_time`."""
        self._ensure_sync_state()
        target = float(target_time)
        dt = self.frame
        gap = target - self.now
        if gap >= dt:
            frames = round(gap / dt)
            self.wait(frames * dt)
        elif gap < -dt:
            self._late_cues.append({
                "cue": round(target, 4),
                "now": round(self.now, 4),
                "late_by": round(-gap, 4),
            })

    def play_until(self, t_end, *animations, **kw):
        """Play animations so they complete at absolute time `t_end` (min 1 frame)."""
        self._ensure_sync_state()
        target = float(t_end)
        dt = self.frame
        run_time = target - self.now
        if run_time < dt:
            self._late_cues.append({
                "cue": round(target, 4),
                "now": round(self.now, 4),
                "late_by": round(dt - run_time, 4),
            })
            run_time = dt
        else:
            run_time = max(1, round(run_time / dt)) * dt
        self.play(*animations, run_time=run_time, **kw)

    # ------------------------------------------------------------------
    # Word-cue & shot-cue dictionary protocol
    # ------------------------------------------------------------------

    def init_cues(self, asr_filename=None, word_cues=None, build_dir=None):
        """Populate `self.cue_times` from ASR JSON if present, else provisional
        `word_cues` or empty silent-preview dict."""
        self._ensure_sync_state()
        fname = asr_filename if asr_filename is not None else self.asr_file
        cues = self.word_cues if word_cues is None else word_cues
        bdir = self.build_dir if build_dir is None else build_dir
        self.cue_times, self.cue_source = load_cue_times(
            fname, cues, build_dir=bdir, chapter_id=self.chapter_id or None,
        )
        self._ordered = sorted(self.cue_times.items(), key=lambda kv: kv[1])
        print(f"[cues] chapter={self.chapter_id or type(self).__name__} "
              f"source={self.cue_source} cues={len(self.cue_times)}")
        return self.cue_times, self.cue_source

    def at(self, cue_key):
        """Wait until `cue_key`'s absolute timestamp using frame-accurate `dt` alignment.

        Uses `1 / config.frame_rate` so 30fps and 60fps renders stay exact and never drift.
        """
        self._ensure_sync_state()
        target = float(self.cue_times[cue_key])
        now = self.now
        dt = self.frame
        gap = target - now
        if gap >= dt:
            frames = round(gap / dt)
            self.wait(frames * dt)
        elif gap < -dt:
            self._late_cues.append({
                "cue": cue_key,
                "target": round(target, 4),
                "now": round(now, 4),
                "late_by": round(-gap, 4),
            })
            print(f"[cues] LATE {cue_key} by {-gap:.3f}s (fps={config.frame_rate})")

    def dur(self, cue_key, cap=None):
        """Frame-aligned span in seconds from `cue_key` to the next cue (or 1.2s fallback)."""
        self._ensure_sync_state()
        start = float(self.cue_times[cue_key])
        nxt = [t for _k, t in self._ordered if t > start]
        span = (nxt[0] - start) if nxt else 1.2
        if cap is not None:
            span = min(span, float(cap))
        dt = self.frame
        frames = max(1, round(span / dt))
        return frames * dt

    # ------------------------------------------------------------------
    # Institutional SFX timeline hooks
    # ------------------------------------------------------------------

    def cue_sound(self, preset_or_file, gain_db=None, label=None, at=None):
        """Record a semantic SFX event (`transition`, `hero_pop`, `counter_tick`, `alert`)
        or explicit audio file with exact scene timestamp into `self._sfx_events`."""
        self._ensure_sync_state()
        t = round(float(self.now if at is None else at), 4)
        key = str(preset_or_file)
        if key in SFX_PRESETS:
            preset = SFX_PRESETS[key]
            preset_name = key
            sfx_path = SFX_DIR / preset["file"]
            resolved_gain = float(preset["gain_db"] if gain_db is None else gain_db)
        else:
            preset_name = label or "custom"
            p = Path(key)
            sfx_path = p if p.is_absolute() else (SFX_DIR / p)
            resolved_gain = float(0.0 if gain_db is None else gain_db)

        event = {
            "t": t,
            "file": str(sfx_path),
            "gain_db": resolved_gain,
            "preset": preset_name,
        }
        if label is not None:
            event["label"] = str(label)
        self._sfx_events.append(event)
        return event

    def export_sfx_timeline(self, out_path=None):
        """Export recorded `self._sfx_events` to a `finalize.py` / `audio_master.py`
        compatible JSON file (`{"sounds": [...]}`)."""
        self._ensure_sync_state()
        if out_path is None:
            if self.sfx_timeline_path is not None:
                out_path = Path(self.sfx_timeline_path)
            else:
                tag = self.chapter_id or type(self).__name__.lower()
                out_path = BUILD_DIR / f"sfx-{tag}.timeline.json"
        else:
            out_path = Path(out_path)

        sounds = sorted(self._sfx_events, key=lambda ev: ev["t"])
        payload = {"sounds": sounds}
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return payload, out_path

    # ------------------------------------------------------------------
    # Non-intrusive SMPTE safe-bounds layout lint
    # ------------------------------------------------------------------

    def _is_lint_excluded(self, mob):
        """Return True for mobjects excluded from SMPTE safe-bounds linting:
        explicit `lint_ignore`, persistent top-left logo, full-bleed background plates,
        and zero-size/invisible placeholders."""
        if getattr(mob, "lint_ignore", False):
            return True
        logo = getattr(self, "_logo_mob", None)
        if logo is not None and mob is logo:
            return True
        z_idx = getattr(mob, "z_index", 0)
        # Persistent header logo uses z_index=1000; full-bleed plates use z_index=-10
        if z_idx >= 1000 or z_idx < 0:
            return True
        try:
            width = float(mob.width)
            height = float(mob.height)
        except Exception:
            return True
        if width <= 1e-6 and height <= 1e-6:
            return True
        # Exclude full-bleed background plates (ImageMobject spanning near full frame)
        if isinstance(mob, ImageMobject) and (width >= 12.5 or height >= 7.0):
            return True
        # Exclude invisible placeholder dots/shapes (e.g. Dot(radius=0.01).set_opacity(0))
        if not getattr(mob, "submobjects", None):
            fill_op = getattr(mob, "get_fill_opacity", lambda: 1.0)()
            stroke_op = getattr(mob, "get_stroke_opacity", lambda: 1.0)()
            if fill_op == 0 and stroke_op == 0:
                return True
        return False

    def lint_frame_bounds(self, bounds=None):
        """Check top-level visible mobjects against 80% SMPTE safe bounds
        `[-6.4, 6.4]` x `[-3.6, 3.6]` (excluding full-bleed plates and top-left logo).

        Non-intrusive: logs and records violations in `self._layout_violations`
        without raising or breaking rendering.
        """
        self._ensure_sync_state()
        x0, x1, y0, y1 = bounds if bounds is not None else self.lint_bounds
        violations = []
        now = round(self.now, 3)

        for mob in list(self.mobjects):
            if self._is_lint_excluded(mob):
                continue
            try:
                left = float(mob.get_left()[0])
                right = float(mob.get_right()[0])
                bottom = float(mob.get_bottom()[1])
                top = float(mob.get_top()[1])
            except Exception:
                continue
            if left < x0 - 1e-3 or right > x1 + 1e-3 or bottom < y0 - 1e-3 or top > y1 + 1e-3:
                label = (
                    getattr(mob, "source_text", None)
                    or getattr(mob, "text", None)
                    or type(mob).__name__
                )
                violation = {
                    "kind": "outside_smpte_safe",
                    "time": now,
                    "mobject": type(mob).__name__,
                    "label": str(label),
                    "bbox": [round(left, 3), round(right, 3), round(bottom, 3), round(top, 3)],
                    "bounds": [x0, x1, y0, y1],
                }
                violations.append(violation)
                self._layout_violations.append(violation)
                logger.warning(
                    "[layout-lint] %s (%s) bbox=%s exceeds SMPTE safe bounds %s at t=%.3fs",
                    violation["mobject"], violation["label"],
                    violation["bbox"], violation["bounds"], now,
                )

        return violations

    # ------------------------------------------------------------------
    # Shared chapter runner
    # ------------------------------------------------------------------

    def _sweep_leaked_mobjects(self, preserve_prev_group=True):
        """Remove stray mobjects from `self.mobjects` while keeping `_logo_mob`
        and (optionally) `_prev_shot_group` required for direct crossfades."""
        keep_ids = set()
        logo = getattr(self, "_logo_mob", None)
        if logo is not None:
            keep_ids.add(id(logo))
            for m in logo.get_family():
                keep_ids.add(id(m))

        prev = getattr(self, "_prev_shot_group", None)
        if preserve_prev_group and prev is not None:
            keep_ids.add(id(prev))
            for m in prev.get_family():
                keep_ids.add(id(m))

        for mob in list(self.mobjects):
            if id(mob) not in keep_ids:
                self.remove(mob)

    def run_chapter_shots(self, shot_classes):
        """Execute `shot_classes` cleanly in sequence, trigger `cue_sound("transition")`
        between shots, run non-intrusive SMPTE layout lint, and prevent mobject leaks."""
        self._ensure_sync_state()
        shots = tuple(shot_classes)
        for idx, cls in enumerate(shots):
            prev_before = getattr(self, "_prev_shot_group", None)
            if idx > 0:
                self.cue_sound(
                    "transition",
                    label=f"{shots[idx - 1].__name__}->{cls.__name__}",
                )
                self._sweep_leaked_mobjects(preserve_prev_group=True)

            had_build = hasattr(self, "build")
            old_build = getattr(self, "build", None) if had_build else None
            if hasattr(cls, "build") and callable(getattr(cls, "build")):
                self.build = lambda _cls=cls: _cls.build(self)
            try:
                cls.construct(self)
            finally:
                if had_build:
                    self.build = old_build
                elif hasattr(self, "build"):
                    delattr(self, "build")

            # If the new shot did not consume the prior shot's crossfade group, clean it up
            if prev_before is not None and getattr(self, "_prev_shot_group", None) is prev_before:
                logo = getattr(self, "_logo_mob", None)
                for m in prev_before.get_family():
                    if m is not logo:
                        self.remove(m)
                self._prev_shot_group = None

            if self.lint_enabled:
                self.lint_frame_bounds()

    def construct(self):
        """Default chapter driver: load cues and run `self.SHOTS` in sequence."""
        self.init_cues(build_dir=self.build_dir)
        self.run_chapter_shots(self.SHOTS)

    def tear_down(self):
        super().tear_down()
        if (self.export_sfx_on_teardown or self.sfx_timeline_path) and getattr(self, "_sfx_events", None):
            self.export_sfx_timeline()


__all__ = [
    "SMPTE_SAFE_BOUNDS",
    "SFX_PRESETS",
    "SFX_DIR",
    "load_cue_times",
    "SyncedChapterScene",
]
