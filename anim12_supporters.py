"""Chapter 12 animated in sequence.

Same settled layouts as the stills; cine() reveals each element with its
own in-shot motion (needle/bar sweeps, counts, focus dimming, Ken Burns
plate). Absolute word sync: every step is tied to a literal narration
word in build/cues-ch11_14.md and will be cued at that word's ASR
t_start at the sync stage — provisional holds here, never summed
durations. Direct crossfade transitions, never through empty indigo."""
from components.sync import SyncedChapterScene
import shots12_supporters as s


class Chapter12(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch12"
    asr_file = "cues-ch11_14-asr.json"
    SHOTS = (
        s.S93ScatteredFields, s.S93bAhmedKazem, s.S94NoMinisterNoBudget,
        s.S95MinisterSolved, s.S96DedicatedMinistry, s.S97SignatureLaw2012,
        s.S98Instructions2025, s.S99MarketActivation,
        s.S100CompetitorNotUnifier, s.S101PowersUnsettled,
    )
