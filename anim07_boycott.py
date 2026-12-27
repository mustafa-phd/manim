"""Chapter 7 animated — word-cue forced-alignment synchronisation.

Every element/movement is bound to a literal spoken word from
`video/script-round36.txt` (lines 35–45: parliament vote boycott, attendance,
administrative expansion, al-Yasiri warning, 300–600 staff, 2027 budget draft,
Article 19, and 20% cancelled vs 10% tax).
"""
from pathlib import Path

from components.sync import SyncedChapterScene
import shots07_boycott as s

BUILD = Path(__file__).resolve().parent

# (cue_key, literal spoken word in video/script-round36.txt, provisional s)
WORD_CUES = [
    ("s45.question", "أعلنت", 0.70),
    ("s45.huquq", "حقوق", 1.85),
    ("s45.ishraqa", "وإشراقة", 3.00),
    ("s45.abshir", "وأبشر", 4.15),
    ("s45.badr", "بدر", 5.30),
    ("s45.independents", "ومستقلين", 6.45),
    ("s46.table", "اعتراض", 10.00),
    ("s46.hero", "خمسة", 12.65),
    ("s46.reasons", "الحكومة", 13.80),
    ("s47.seats", "حضر", 17.50),
    ("s47.present", "ميتين", 18.65),
    ("s47.total", "تلثمية", 19.80),
    ("s47.absent", "ثمانية", 20.95),
    ("s48.declared", "ثمنطعش", 24.00),
    ("s48.q", "فما", 25.15),
    ("s48.absent", "الغايبين", 26.30),
    ("s49.door", "لباب", 29.85),
    ("s49.door_lab", "محاصصة", 31.00),
    ("s49.posts", "المناصب", 33.30),
    ("s49.wanted", "تقلل", 34.45),
    ("s50.who", "هيام", 38.00),
    ("s50.trunk", "وحذّرت", 39.15),
    ("s50.branches", "الهيكل", 40.30),
    ("s50.dept", "خمسة", 41.45),
    ("s50.leaves", "وعشرات", 42.60),
    ("s50.section", "خمسة", 43.75),
    ("s51.departments", "خمسة", 47.30),
    ("s51.dozens", "وعشرات", 48.45),
    ("s51.over75", "وبعض", 49.60),
    ("s51.unit", "وحدة", 50.75),
    ("s52.question", "واستشهدت", 56.60),
    ("s52.cited", "تسعمية", 57.75),
    ("s52.published", "خمسمية", 58.90),
    ("s52.clash", "بينما", 60.05),
    ("s52b.start300", "تلثمية", 61.20),
    ("s52b.to600", "ستمية", 62.35),
    ("s52b.question", "تشمل", 63.50),
    ("s52b.staff4000", "أربعة", 64.65),
    ("s53.building", "قسم", 68.20),
    ("s53.roof", "شعبة", 69.35),
    ("s53.crane", "مناصب", 70.50),
    ("s53.late", "منين", 71.65),
    ("s53e.discussed", "بخمسطعش", 72.80),
    ("s53e.statement", "بيان", 73.95),
    ("s53e.reports", "تقارير", 75.10),
    ("s53e.two", "روايتان", 76.25),
    ("s53e.update", "تأجل", 77.40),
    ("s53b.draft", "موازنة", 78.55),
    ("s53b.ten", "عشرة", 79.70),
    ("s53b.scope", "الهاتف", 80.85),
    ("s53b.description", "وصفها", 82.00),
    ("s53b.draft_note", "الرسمي", 83.15),
    ("s53f.attrib", "المرسومي", 86.70),
    ("s53f.fees", "رسوم", 87.85),
    ("s53f.creators", "وصناع", 89.00),
    ("s53f.norate", "بلا", 90.15),
    ("s53c.article", "تسعطعش", 93.70),
    ("s53c.attrib", "استعراض", 94.25),
    ("s53c.who", "الوزراء", 94.85),
    ("s53c.retain", "والاحتفاظ", 96.00),
    ("s53c.eighty", "بثمانين", 97.15),
    ("s53c.includes", "تشمل", 98.30),
    ("s53d.twenty", "عشرين", 101.85),
    ("s53d.cancelled", "ألغى", 103.00),
    ("s53d.ten", "العشرة", 104.15),
    ("s53d.basis", "أساس", 105.30),
]


class Chapter07(SyncedChapterScene):
    animate_mode = True
    chapter_id = "ch07"
    asr_file = "cues-ch05_07-asr.json"
    word_cues = WORD_CUES
    build_dir = BUILD
    CAMERA_FOCUS_PUSHES = {
        "S47Attendance261": {"phi_deg": 18.0, "theta_deg": -12.0, "zoom": 1.07, "run_time": 0.65, "restore": True},
        "S50YasiriWarning": {"phi_deg": 20.0, "theta_deg": 12.0, "zoom": 1.08, "run_time": 0.70, "restore": True},
        "S52Number950vs590": {"phi_deg": 18.0, "theta_deg": -12.0, "zoom": 1.08, "run_time": 0.65, "restore": True},
        "S53PostsBeforeBudget": {"phi_deg": 18.0, "theta_deg": -14.0, "zoom": 1.07, "run_time": 0.65, "restore": True},
        "S53DTax20CancelledVs10": {"phi_deg": 22.0, "theta_deg": 14.0, "zoom": 1.09, "run_time": 0.70, "restore": True},
    }
    SHOTS = (
        s.S45BoycottBlocs, s.S46WhyBoycott, s.S47Attendance261,
        s.S48BoycottersVsAbsent, s.S49QuotaFear, s.S50YasiriWarning,
        s.S51SecondFormula, s.S52Number950vs590, s.S52bStaff300to600,
        s.S53PostsBeforeBudget, s.S53ETwoBudgetDates, s.S53BBudgetTax10,
        s.S53FCelebrityAdFees, s.S53CArticle19Retain80,
        s.S53DTax20CancelledVs10,
    )

    def cue_chapter_sfx(self):
        """Schedule Chapter 7 institutional SFX beats anchored to WORD_CUES."""
        self.cue_sound("hero_pop", label="ch07.s45_boycott_blocs", at=self.cue_times.get("s45.question", 0.70))
        self.cue_sound("counter_tick", label="ch07.s47_attendance_261", at=self.cue_times.get("s47.present", 18.65))
        self.cue_sound("alert", label="ch07.s50_yasiri_warning", at=self.cue_times.get("s50.trunk", 39.15))
        self.cue_sound("counter_tick", label="ch07.s52_number_clash", at=self.cue_times.get("s52.cited", 57.75))
        self.cue_sound("alert", label="ch07.s53c_article19_retain80", at=self.cue_times.get("s53c.eighty", 97.15))
        self.cue_sound("stinger", label="ch07.s53d_tax_20_vs_10", at=self.cue_times.get("s53d.cancelled", 103.00))

    def construct(self):
        self.init_cues(build_dir=self.build_dir, alignment_path=self.alignment_path)
        self.cue_chapter_sfx()
        self.run_chapter_shots(self.SHOTS)
        self.camera_focus_push(
            zoom=1.06,
            phi_deg=14.0,
            theta_deg=-10.0,
            run_time=0.60,
            restore=True,
            label="ch07.outro_focus",
        )


load_cue_times = Chapter07.load_cues
