"""Chapter 9 animated (S66-S76 in sequence; helium7-C merged
S74+S75 into the single S74CourtCase, S75 deleted), real-media language.

In-shot motion lives in shots09_science (document zooms, timeline
traveller, counters, sound arcs, stamp pulse, scales tilt, Ken
Burns); transitions crossfade directly. Absolute word-level sync: every
element/motion is bound to a literal trigger word in
build/cues-ch08_10.md and fires at that word's ASR start time when
the voice exists; provisional holds here are NOT the final timing.
"""
from components.sync import SyncedChapterScene
import shots09_science as s


class Chapter09(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch09"
    asr_file = "cues-ch08_10-asr.json"
    SHOTS = (
        s.S66NoExplanation, s.S67Founded2003, s.S68Merged2015, s.S69NineYears,
        s.S70Law17, s.S71FourThousand, s.S72Protests, s.S73PmGuarantee,
        s.S74CourtCase, s.S76ResearchFuture,
    )
