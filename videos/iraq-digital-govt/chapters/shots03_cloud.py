"""Chapter 3 (S18–S20 + S19b Google/Commerce) — Ground-up RTL Studio Rebuild (Wave 25C).

Covers Goal 3 (data localization & national cloud, existing Aug 2023 National
Data Center, Dec 13–14 2026 meetings with كوكل & British Commerce, and the
ownership/duplication question) using Wave 25B RTL primitives on `RTLGrid`.
"""
from __future__ import annotations

from manim import DOWN, Group, ThreeDScene

from chapters._helpers import (
    CH02_PLATES,
    ar_text,
    comparison_columns,
    glass_card,
    iraq_map_mob,
    rtl_grid,
    show_cued as show,
    timeline_nodes_rtl,
)
from components.badges import emblem_medallion
from components.tokens import C
from pipeline.common import CORAL, GOLD, TEAL

CREAM = C.CREAM


def _ch03_plate(
    rel: str,
    *,
    darken: float = 0.40,
    tint: float = 0.28,
    focus=(0.5, 0.5),
    crop=None,
    scrims=(("top", 0.88, 0.46), ("bottom", 0.90, 0.52)),
):
    return CH02_PLATES.ext_plate(
        rel,
        darken=darken,
        tint=tint,
        focus=focus,
        sat=1.12,
        crop=crop,
        scrims=scrims,
    )


class S18CloudPromise(ThreeDScene):
    """Goal 3: Data localization & sovereign national cloud with glowing Iraq
    map (or cloud medallion fallback) and right-aligned data-protection bullets."""

    def construct(self):
        plate_mob = _ch03_plate(
            "s18_iraqi_cloud_promise.jpg",
            darken=0.40,
            tint=0.28,
            focus=(0.55, 0.5),
            crop=(0.16, 0.0, 1.0, 1.0),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الهدف الثالث: توطين البيانات",
            kicker="وين تنحفظ بيانات المواطن؟",
            accent=TEAL,
            title_size=48,
        )

        card = glass_card(
            "السحابة الوطنية وحماية البيانات",
            bullets=[
                "استضافة أنظمة الدوائر داخل العراق",
                "بلا قانون عام نافذ لحماية البيانات",
            ],
            accent=TEAL,
            icon_name="shield-lock-fill",
            width=6.6,
            min_height=2.9,
            title_size=40,
            body_size=38,
            accent_bar="both",
        )

        try:
            iraq = iraq_map_mob(height=2.45)
        except FileNotFoundError:
            iraq = emblem_medallion(
                "cloud-check-fill",
                color=TEAL,
                radius=1.18,
                fill=C.SURFACE_DEEP,
                icon_scale=1.05,
                stroke_width=4.0,
            )

        inside = ar_text("داخل العراق", size=40, color=GOLD, alignment="CENTER")
        map_col = Group(iraq, inside).arrange(DOWN, buff=0.22)
        grid.split(card, map_col, buff=0.60, header_mob=hdr, gap=0.32)

        show(
            self,
            "S18",
            plate_mob,
            None,
            [
                ("توطين", hdr, "rise"),
                ("البيانات", card, "rise"),
                ("داخل", iraq, "draw"),
                ("البلد", inside, "rise"),
                ("سحابة", card, "pulse"),
                ("حماية", None, "none"),
            ],
        )


class S19CloudExists(ThreeDScene):
    """National Data Center already opened in Aug 2023 and hosts the national
    cloud before the new ministry's 2026 cooperation memos."""

    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "s19_national_cloud_2023.jpg",
            "s19_datacenter_transfer_2025.jpg",
            darken=0.42,
            tint=0.26,
            seam=0.5,
            rfocus=(0.52, 0.5),
            lfocus=(0.55, 0.5),
            rsat=1.12,
            lsat=1.14,
            scrims=(("top", 0.86, 0.44), ("bottom", 0.92, 0.50)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "السحابة موجودة قبل الوزارة",
            kicker="مركز البيانات الوطني منذ آب ٢٠٢٣",
            accent=TEAL,
            title_size=48,
        )
        cols = comparison_columns(
            "آب ٢٠٢٣ — مركز قائم",
            "٢٠٢٦ — تعاون جديد",
            right_items=[
                "افتتاح المركز الوطني",
                "يوفر السحابة الحكومية",
            ],
            left_items=[
                "مذكرات تعاون جديدة",
                "فوق القائم أم موازٍ؟",
            ],
            right_accent=TEAL,
            left_accent=GOLD,
            right_icon="hdd-stack-fill",
            left_icon="file-earmark-check-fill",
            col_width=5.15,
            min_height=2.6,
            buff=0.42,
        )
        grid.place_in_body(cols, header_mob=hdr, gap=0.32)

        show(
            self,
            "S19",
            plate_mob,
            None,
            [
                ("انفتح", hdr, "rise"),
                ("وعشرين", cols.right_col, "pop"),
                ("مذكرة", cols.left_col, "pop"),
                ("وطنية", cols.left_col, "pulse"),
            ],
        )


class S19bGoogleCommerce(ThreeDScene):
    """RTL timeline of Dec 13–14, 2026: meeting with كوكل regional director &
    Commerce (UK), signing MOU with Commerce only — MOU != operating data center."""

    def construct(self):
        plate_mob = _ch03_plate(
            "s19b_cloud_timeline_infrastructure.jpg",
            darken=0.42,
            tint=0.36,
            focus=(0.5, 0.45),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "المذكرة ليست مركزاً مشتغلاً",
            kicker="كوكل وكوميرس — كانون الأول ٢٠٢٦",
            accent=GOLD,
            title_size=48,
        )

        tl = timeline_nodes_rtl(
            [
                ("13 كانون الأول", "اجتماع مع كوكل وكوميرس", TEAL),
                ("14 كانون الأول", "مذكرة تعاون مع كوميرس فقط", GOLD),
                ("الواقع اليوم", "لا استثمار ملزم من كوكل", CORAL),
            ],
            orientation="vertical",
            accent=GOLD,
            max_item_width=10.6,
            label_size=38,
            tag_size=38,
            buff=0.22,
        )
        grid.place_in_body(tl, header_mob=hdr, gap=0.30, align="RIGHT", valign="CENTER")

        show(
            self,
            "S19b",
            plate_mob,
            None,
            [
                ("اجتمع", Group(hdr, tl.rail), "rise"),
                ("كوكل", tl.rows[0], "pop"),
                ("كوميرس", tl.rows[0], "pulse"),
                ("مذكرة", tl.rows[1], "pop"),
                ("وقّعت", tl.rows[1], "pulse"),
                ("استعداد", None, "none"),
                ("مشتغل", tl.rows[2], "pop"),
                ("ملزماً", tl.rows[2], "pulse"),
            ],
        )


class S20CloudQuestion(ThreeDScene):
    """Decision fork: build on the 2023 national data center or open a parallel
    line — at what cost and who owns the data?"""

    def construct(self):
        plate_mob = _ch03_plate(
            "s20_cloud_parallel_or_continue.jpg",
            darken=0.72,
            tint=0.14,
            focus=(0.50, 0.50),
            scrims=(("top", 0.56, 0.30), ("bottom", 0.58, 0.32)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تكملون الموجود لو خط ثاني؟",
            kicker="بأي كلفة؟ ومنو يملك البيانات؟",
            accent=GOLD,
            title_size=40,
        )
        cols = comparison_columns(
            "إكمال مركز ٢٠٢٣",
            "فتح خط موازٍ",
            right_items=[
                "البناء على القائمة",
                "تجنب ازدواج الصرف",
            ],
            left_items=[
                "ازدواج مراكز وكلفة",
                "منو يملك البيانات؟",
            ],
            right_accent=TEAL,
            left_accent=GOLD,
            right_icon="cloud-check-fill",
            left_icon="diagram-3-fill",
            col_width=5.40,
            min_height=2.2,
            height_budget=3.3,
            buff=0.34,
        )
        grid.place_in_body(cols, header_mob=hdr, gap=0.22)

        show(
            self,
            "S20",
            plate_mob,
            None,
            [
                ("تكملون", hdr, "rise"),
                ("الموجود", cols.right_col, "pop"),
                ("خط ثاني بصفّه؟", cols.left_col, "pop"),
                ("يملك", cols.left_col, "pulse"),
            ],
        )


__all__ = [
    "S18CloudPromise",
    "S19CloudExists",
    "S19bGoogleCommerce",
    "S20CloudQuestion",
]
