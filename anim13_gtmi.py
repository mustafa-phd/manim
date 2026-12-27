"""Chapter 13 animated in sequence.

Same settled layouts as the stills; cine() reveals each element with its
own in-shot motion (needle/bar sweeps, counts, focus dimming, Ken Burns
plate). Absolute word sync: every step is tied to a literal narration
word in build/cues-ch11_14.md and will be cued at that word's ASR
t_start at the sync stage — provisional holds here, never summed
durations. Direct crossfade transitions, never through empty indigo."""
from components.sync import SyncedChapterScene
import shots13_gtmi as s


class Chapter13(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch13"
    asr_file = "cues-ch11_14-asr.json"
    # narration order: S102 S102b(core ~60 at «بالأنظمة الأساسية حوالي ستين»)
    # S103 S105 S104 S107 S106 S108 S109 S110 (S106 once, at
    # «أرقام المحاور مقرّبة»)
    SHOTS = (
        s.S102GtmiRecall, s.S102bCore60, s.S103Services64, s.S105Engagement25,
        s.S104Enablers36, s.S107RealProblem, s.S106CoreAndTotal,
        s.S108SaudiJordan, s.S109JordanOneEntity, s.S110Benchmark,
    )
