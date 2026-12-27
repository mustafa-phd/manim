"""Audio-locked scenes for Manim Community >= 0.21.

Cues are ABSOLUTE times in seconds on the narration timeline (the ASR/alignment ledger). Elapsed time
is read from Scene.time, which counts rendered frames. Never add up requested durations: a `wait`
with no updaters rounds down to whole frames, everything else rounds up, minimum 1 frame (measured:
10 x wait(0.01) at 60 fps lasts 0.167 s, not 0.1 s), and the error accumulates.

    class Video(SyncedScene):
        audio_duration = 187.52                 # global end time of this scene (ffprobe of the narration)
        def construct(self):
            for i, (s, e) in enumerate(spans):  # spans = spans_from_starts(starts, audio_duration)
                self.next_section(f"s{i:02d}")
                self.sync_to(s)
                self.play_until(s + 1.0, reveal_rtl(label))
                self.cue_sound("sfx/pop.wav")   # lands at the current time
            self.sync_to(self.audio_duration)

Chapters (parallel rendering): split a long video into several Scene classes, one per chapter. Give each
`t0` (chapter start on the narration timeline) and `audio_duration` (chapter end on the same timeline);
cue with global times as usual. Render the classes in parallel (one --media_dir each), then join the
clips: `ffmpeg -f concat -safe 0 -i list.txt -c copy silent.mp4`.

Layout lint runs after every play (see layout_lint.py); issues land in the timeline report.
"""
import json
import math
from pathlib import Path

from manim import ThreeDScene, config

from layout_lint import active_count, lint_scene, summarize


def spans_from_starts(starts, audio_dur):
    """starts: time (s) of the first word of every sentence, strictly ascending.

    Span i runs from starts[i] to starts[i+1] (last: to audio_dur), so the natural pauses
    sit inside the preceding span. Asserts lead-in + all spans == audio duration.
    """
    assert starts and all(b > a for a, b in zip(starts, starts[1:])), "starts must be strictly ascending"
    assert audio_dur > starts[-1], "audio ends before the last sentence starts"
    spans = list(zip(starts, starts[1:] + [audio_dur]))
    total = starts[0] + sum(e - s for s, e in spans)
    assert abs(total - audio_dur) < 1e-6, f"ledger sums to {total}, audio is {audio_dur}"
    return spans


class SyncedScene(ThreeDScene):
    audio_duration = None   # global end time (s) of this scene on the narration timeline
    t0 = 0.0                # global start time (s) of this scene (chapters)
    tolerance_frames = 2    # allowed end mismatch
    timeline_path = None    # default: <SceneName>.timeline.json in the working directory
    lint = True             # layout lint after every play
    lint_strict = True      # True: raise at the end if the lint found anything (set False on subclass/instance to opt out)
    lint_max_active = 6
    empty_max = 0.4         # seconds of empty screen tolerated (dead air)
    lint_bounds = None      # (x0, x1, y0, y1); default: theme.safe_bounds() or the 90 % title-safe area

    def setup(self):
        super().setup()
        self._sections, self._sounds, self._late, self._issues = [], [], [], []
        self._empty_run = 0.0

    @property
    def frame(self):
        return 1 / config.frame_rate

    @property
    def now(self):
        """Current time on the global narration timeline."""
        return self.t0 + self.time

    def sync_to(self, t):
        """Hold the current frame until global time t (no-op if already there or later)."""
        gap = t - self.now
        if gap >= self.frame:
            self.wait(gap)
        elif gap < -self.frame:
            self._late.append({"cue": round(t, 3), "now": round(self.now, 3)})

    def play_until(self, t_end, *animations, **kw):
        """Play so the animations finish at global time t_end (minimum: one frame)."""
        run_time = t_end - self.now
        if run_time < self.frame:
            self._late.append({"cue": round(t_end, 3), "now": round(self.now, 3)})
            run_time = self.frame
        self.play(*animations, run_time=run_time, **kw)

    def play(self, *args, **kw):
        was_empty, t_before = active_count(self) == 0, self.now
        super().play(*args, **kw)
        if self.lint and not config.dry_run:
            if was_empty and active_count(self) == 0:           # nothing visible during this whole play/wait
                self._empty_run += self.now - t_before
                if self._empty_run > self.empty_max:
                    self._issues.append({"kind": "empty_screen", "time": round(self.now, 3), "_id": ("empty", round(self.now - self._empty_run, 2)),
                                         "detail": f"nothing but brand marks on screen for {self._empty_run:.2f}s since {self.now - self._empty_run:.2f}s"})
            else:
                self._empty_run = 0.0
            bounds = self.lint_bounds
            if bounds is None:
                try:
                    from theme import safe_bounds
                    bounds = safe_bounds()
                except ImportError:
                    bounds = None
            self._issues += lint_scene(self, bounds=bounds, max_active=self.lint_max_active)

    def next_section(self, name="unnamed", *args, **kw):
        """Logs the section start time and the index of its first animation (for `-n first,last`)."""
        self._sections.append({"name": name, "t": round(self.now, 4), "first_play": self.renderer.num_plays})
        super().next_section(name, *args, **kw)

    def cue_sound(self, path, at=None, gain_db=0.0):
        """Record a sound effect for the ffmpeg mix (finalize.py). Manim's own mixer is not used."""
        t = self.now if at is None else at
        self._sounds.append({"file": str(path), "t": round(t, 4), "gain_db": gain_db})

    def tear_down(self):
        super().tear_down()
        partial = config.from_animation_number > 0 or math.isfinite(config.upto_animation_number)
        if partial:
            return  # a -n re-render stops early: nothing to verify or record
        layout = summarize(self._issues)
        report = {
            "fps": config.frame_rate, "t0": self.t0, "t_end": round(self.now, 4), "plays": self.renderer.num_plays,
            "audio_duration": self.audio_duration, "sections": self._sections, "sounds": self._sounds,
            "late_cues": self._late, "layout_issues": layout,
        }
        path = Path(self.timeline_path or f"{type(self).__name__}.timeline.json")
        path.write_text(json.dumps(report, ensure_ascii=False, indent=1))
        problems = []
        if self.audio_duration is not None and abs(self.now - self.audio_duration) > self.tolerance_frames * self.frame:
            problems.append(f"video ends at {self.now:.3f}s vs audio {self.audio_duration}s")
        if self._late:
            problems.append(f"{len(self._late)} late cue(s), first: {self._late[0]}")
        if layout and self.lint_strict:
            problems.append(f"{len(layout)} layout issue(s), first: {layout[0]}")
        if problems:
            raise AssertionError("SYNC/LAYOUT FAILED: " + "; ".join(problems) + f" (see {path})")
        if layout:
            print(f"[layout lint] {len(layout)} issue(s) recorded in {path}: fix them before the final render")
