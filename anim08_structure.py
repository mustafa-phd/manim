"""Chapter 8 animated (S54-S65 in sequence), real-media language.

In-shot motion lives in shots08_structure (counters, pulses, paths,
falling words, Ken Burns); transitions crossfade directly image-to-image. Absolute word-level sync:
every element/motion is bound to a literal trigger word in
build/cues-ch08_10.md and fires at that word's ASR start time when
the voice exists; provisional holds here are NOT the final timing.
"""
from components.sync import SyncedChapterScene
import shots08_structure as s


class Chapter08(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch08"
    asr_file = "cues-ch08_10-asr.json"
    # helium4-C: S64 «من الطين إلى النور» deleted from this
    # chapter -- spoken once, early (clay already at S06), it
    # sat between S62 and S65 where its sentence never occurs.
    # helium12-B: S58 (five-body name list) deleted -- it
    # repeated S54's count, S59's origin map and S61's roof;
    # sequence runs S57 -> S59 directly. cues-ch08_10.md and
    # the helium manifest still carry S58 and need the
    # matching removal/re-attachment (see shots08 tombstone).
    SHOTS = (
        s.S54NotFromZero, s.S55SevenDirectorates, s.S56TheCompany,
        s.S57StaffWithoutAssets, s.S59WhereFrom, s.S60BuiltOnTransferred,
        s.S61ToolsExisted, s.S62NameShrunk, s.S65NotCosmetic,
    )
