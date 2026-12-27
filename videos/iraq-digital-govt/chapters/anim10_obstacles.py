"""Chapter 10 animated — word-cue forced-alignment synchronisation."""
from pipeline import ensure_episode_on_sys_path

ensure_episode_on_sys_path()
from chapters.anim_base import ChapterDriver, focus
from chapters import shots10_obstacles as s

WORD_CUES = [
    ("rehook.ch10_peak_payoff", "النتيجة الفاصلة باختبار الحساب والقانون سوا واضحة هسه", 0.0),
    ("s77.disconnect", "وينقطع الاتصال", 1.6),
    ("s78.obstacles", "اتصال المواطن", 3.2),
    ("s79.paper", "تعال راجع بالورق", 6.4),
    ("s80.gateways", "سترايب وباي بال", 9.8),
    ("s81.two_layers", "بطبقتين", 13.0),
    ("s81.areeba", "عمولة أريبا", 14.8),
    ("s81b.sale_100k", "بيع مية ألف", 18.0),
    ("s81c.plan_limits", "حدّه الأدنى", 21.4),
    ("s81c.third_plan", "وبخطة ثالثة", 23.2),
    ("s81d.local", "ثانياً، المحلي", 26.4),
    ("s81d2.small", "ثالثاً، العملية الصغيرة", 29.8),
    ("s81e.alternatives", "رابعاً، البدائل", 33.2),
    ("s82.system4", "نظام التجارة الإلكترونية", 36.6),
    ("s83.dispute", "بنزاع الدفع", 40.0),
    ("s84.ai_ground", "والكهرباء والتبريد", 43.4),
    ("s85.who_leads", "منو يقود المنظومة", 46.8),
    ("s86.sovereignty", "السيادة الرقمية", 50.2),
]


class Chapter10(ChapterDriver):
    chapter_id = "ch10"
    asr_file = "cues-ch08_10-asr.json"
    word_cues = WORD_CUES
    CAMERA_FOCUS_PUSHES = {
        "S78ThreeObstacles": focus(18.0, -12.0, 1.07, 0.65),
        "S80GatewaysUnavailable": focus(18.0, 10.0, 1.07, 0.65),
        "S81bSaleEffect": focus(20.0, 14.0, 1.08, 0.70),
        "S84AiNeedsGround": focus(22.0, -14.0, 1.08, 0.70),
        "S85WhoIsResponsible": focus(20.0, 12.0, 1.08, 0.70),
        "S86SameSlogan": focus(16.0, -10.0, 1.06, 0.60),
    }
    SHOTS = (
        s.S77AppBreaksDayOne, s.S78ThreeObstacles, s.S79ElectronicThenPaper,
        s.S80GatewaysUnavailable, s.S81CommissionCap, s.S81bSaleEffect,
        s.S81cPlanLimits, s.S81dLocal, s.S81d2Small, s.S81eAlternatives,
        s.S82EcommerceSystem, s.S83NoDisputeMechanism, s.S84AiNeedsGround,
        s.S85WhoIsResponsible, s.S86SameSlogan,
    )
    RETENTION_BEATS = (
        ("rehook.ch10_peak_payoff", "ch10.rehook_peak_payoff", "peak_payoff_60_70"),
    )

    def cue_chapter_sfx(self):
        self.cue_sound("stinger", label="ch10.rehook_peak_payoff", at=self.cue_at("rehook.ch10_peak_payoff", 0.0))
        self.cue_sound("alert", label="ch10.s77_connection_drop", at=self.cue_at("s77.disconnect", 1.6))
        self.cue_sound("hero_pop", label="ch10.s80_gateways_blocked", at=self.cue_at("s80.gateways", 9.8))
        self.cue_sound("counter_tick", label="ch10.s81b_sale_100k_fee", at=self.cue_at("s81b.sale_100k", 18.0))
        self.cue_sound("alert", label="ch10.s83_payment_dispute", at=self.cue_at("s83.dispute", 40.0))
        self.cue_sound("transition", label="ch10.s84_ai_ground", at=self.cue_at("s84.ai_ground", 43.4))
        self.cue_sound("stinger", label="ch10.s86_digital_sovereignty", at=self.cue_at("s86.sovereignty", 50.2))

    def construct(self):
        self.run_standard_chapter()
        self.camera_focus_push(**self.outro_focus_kwargs())


load_cue_times = Chapter10.load_cues
