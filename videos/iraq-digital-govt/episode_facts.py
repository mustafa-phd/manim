"""Canonical frozen episode statistics and Arabic figure labels (Round 36).

Single source of truth shared across chapter shots, bilingual captions
(`videos/iraq-digital-govt/captions/`), and 4K thumbnails (`pipeline/thumbnail_gen.py`),
eliminating factual drift against `videos/iraq-digital-govt/metadata_seo.md`
and `videos/iraq-digital-govt/script-round36.txt`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

@dataclass(frozen=True)
class EpisodeFacts:
    """Immutable canonical episode figures for the Iraq Digital Economy episode."""

    # E-commerce annual sales volume (USD billions) — Al-Masalah / Minister statement (23 Nov 2026)
    ecommerce_sales_billions: float = 5.6
    ecommerce_sales_ar: str = "5.6 مليار"
    ecommerce_sales_ar_full: str = "5.6 مليار دولار"

    # Theoretical corporate profit tax range (15% tax on 10%-20% net margin, USD millions)
    profit_tax_low_millions: int = 84
    profit_tax_high_millions: int = 168
    profit_tax_range_ar: str = "84–168 مليون"
    profit_tax_low_ar: str = "84 مليون"
    profit_tax_high_ar: str = "168 مليون"

    # Impossible tax ceiling if 15% were levied on 100% of gross sales (USD millions)
    impossible_tax_ceiling_millions: int = 840
    impossible_tax_ceiling_ar: str = "840 مليون"

    # Currency issued outside banks (Central Bank of Iraq, Sep 2026)
    cash_outside_banks_percent: int = 94
    cash_outside_banks_fraction: float = 0.94
    cash_outside_banks_ar: str = "94%"
    cash_outside_banks_indic_ar: str = "٩٤٪"

    # Additional canonical benchmarks referenced across chapters & metadata
    corporate_tax_rate_percent: int = 15
    oil_revenue_share_percent: int = 88
    gtmi_iraq_score: float = 46.42
    # GTMI neighbor scores (World Bank GTMI — matching S108SaudiJordan & script-round36.txt)
    gtmi_saudi_score: float = 99.64
    gtmi_saudi_score_ar: str = "99.64"
    gtmi_jordan_score: float = 91.40
    gtmi_jordan_score_ar: str = "91.40"
    gtmi_economies_count_ar: str = "197 اقتصاداً"
    gtmi_scale_label_ar: str = "من 100 · 197 اقتصاداً"
    gtmi_saudi_group_label_ar: str = "السعودية · الفئة A"
    gtmi_jordan_group_label_ar: str = "الأردن · الفئة A"
    gtmi_iraq_group_label_ar: str = "العراق · الفئة C"

    # Jordan's former & current ministry names (used strictly for Jordan in S109JordanOneEntity)
    jordan_former_ministry_name_ar: str = "وزارة الاتصالات وتكنولوجيا المعلومات"
    jordan_current_ministry_name_ar: str = "وزارة الاقتصاد الرقمي والريادة"

    # Mudher Mohammed Salih & Mustafa Sanad canonical official titles
    mudher_salih_title_ar: str = "المستشار المالي لرئيس الوزراء"
    mustafa_sanad_title_ar: str = "وزير الاتصالات مصطفى سند"

    # Hedged tax basis comparison strip (script-round36.txt:L45)
    tax_basis_hedged_strip_ar: str = "أساس الحساب ممكن يختلف بين النسبتين"

    # Data Governance committee & approved framework (Dec 17, 2026)
    data_governance_committee_ar: str = "اللجنة العليا للتحول الرقمي والذكاء الاصطناعي"
    data_governance_framework_ar: str = "الإطار الوطني لحوكمة البيانات"

    # Al-Darraji technical advisor tenure (Nov 2022 – Sep 2025)
    aldarraji_advisor_start_year: int = 2022
    aldarraji_advisor_end_year: int = 2025
    aldarraji_advisor_tenure_ar: str = "2022–2025"
    aldarraji_advisor_tenure_full_ar: str = "تشرين الثاني 2022 – أيلول 2025"
    # Customs revenue (2025, canonical script: 2.4–2.6T IQD, > $1.8B)
    customs_revenue_iqd_low_trillions: float = 2.4
    customs_revenue_iqd_high_trillions: float = 2.6
    customs_revenue_iqd_range_ar: str = "2.4–2.6 تريليون"
    customs_revenue_usd_floor_billions: float = 1.8
    customs_revenue_usd_floor_ar: str = "1.8 مليار دولار"

    # Central Bank of Iraq (CBI) official USD/IQD selling rate to banks (`cbi.iq`, effective Oct 7, 2026)
    # Buy 1,500 / Official Sell to banks 1,510 / Sell 2 1,520 IQD/USD
    cbi_official_rate_iqd: int = 1510
    cbi_official_rate_ar: str = "1,510"

    # Historical 2025 fiscal-year CBI official selling rate to banks (2025-only, through early Oct 2026)
    # Used strictly for 2025 historical fiscal-year actuals (109T IQD oil, 14.977T IQD non-oil, 2.4–2.6T IQD customs)
    cbi_official_rate_2025_iqd: int = 1310
    cbi_official_rate_2025_ar: str = "1,310"

    # Nov 2026 dinar unit-error conversion: 5.6B IQD ÷ 1,510 IQD/USD = $3,708,609.27 ≈ $3.7M
    dinar_conversion_usd_millions: float = 3.7
    dinar_conversion_usd_ar: str = "3.7"
    dinar_conversion_usd_full_ar: str = "3.7 مليون دولار"

    # Non-oil actual revenue (2025 fiscal year only: 14.977T IQD / 1,310 IQD/USD = $11.43B)
    non_oil_revenue_iqd_trillions: float = 14.977
    non_oil_revenue_iqd_ar: str = "14.977 تريليون دينار"
    non_oil_revenue_usd_billions: float = 11.43
    non_oil_revenue_usd_ar: str = "11.43 مليار دولار"
    non_oil_revenue_usd_en: str = "$11.43B"

    # Category B caveated figures (Round 36 — never render bare uncaveated staff/savings literals)
    # Research Authority staff (`round36-item-148`: ~4,000 staff & researchers, no published staffing table)
    research_authority_staff_approx: int = 4000
    research_authority_staff_ar: str = "حوالي 4,000"
    research_authority_staff_caveat_ar: str = "بلا جدول ملاك منشور"
    research_authority_staff_full_ar: str = "حوالي 4,000 (بلا جدول ملاك منشور)"
    research_authority_staff_en: str = "~4,000"
    research_authority_staff_2015_approx: int = 11000
    research_authority_staff_2015_ar: str = "11,000"

    # Draft law 3-month promise (`round36-item-143`: no published primary source)
    draft_law_deadline_caveat_ar: str = "بلا مصدر منشور"
    draft_law_deadline_full_ar: str = "أجل 3 أشهر (غير ملزم — بلا مصدر منشور)"

    # Cabinet Decision 590 / merged entities (`round36-item-146`: unpublished cabinet decision text)
    merged_entities_caveat_ar: str = "قرار غير منشور"
    merged_entities_full_ar: str = "5 جهات منقولة (قرار غير منشور)"

    # Feasibility study 133 pages (`round36-item-147`: unverified attributed claim)
    feasibility_study_caveat_ar: str = "ادعاء منقول بلا وثيقة منشورة"
    feasibility_study_pages_caveated_ar: str = "133 صفحة (بلا وثيقة منشورة)"

    # Yasiri staffing/structure warning (`round36-item-144`: Category B secondary-source estimate)
    yasiri_departments_min: int = 25
    yasiri_departments_min_ar: str = "25 قسماً على الأقل"
    yasiri_secondary_source_caveat_ar: str = "مصدر ثانوي غير موثق رسمياً"
    yasiri_departments_caveated_ar: str = "25 قسماً على الأقل (مصدر ثانوي)"

    # 2027 draft budget Article 19 & Dec 29, 2026 Cabinet session date-qualified status
    budget_2027_draft_label_ar: str = "مسودة موازنة 2027"
    budget_2027_article19_title_ar: str = "المادة 19 — مسودة موازنة 2027"
    budget_2027_cabinet_session_date_ar: str = "29 كانون الأول 2026"
    budget_2027_cabinet_session_status_ar: str = "تأجل التصويت للثلاثاء 29 كانون الأول 2026 — لم تُصوَّت بعد حتى ذلك التاريخ"
    budget_2027_cabinet_session_status_en: str = "Postponed to Tue Dec 29, 2026 — unvoted as of Dec 29, 2026"
    budget_2027_unvoted_short_ar: str = "مسودة لم تُصوَّت بعد"

    # Historical parliamentary citation vs canonical active ministry name
    parliament_quoted_ministry_name_ar: str = "الاقتصاد الرقمي والحوكمة والعلوم والتكنولوجيا"
    canonical_ministry_name_ar: str = "وزارة الاقتصاد الرقمي"

    # Ministry staffing targets (announced start ~300, undated target ~600)
    ministry_staff_start_target: int = 300
    ministry_staff_start_ar: str = "300"
    ministry_staff_growth_target: int = 600
    ministry_staff_growth_ar: str = "600"

    # Reported efficiency savings ($150M claim, not direct new treasury revenue)
    reported_savings_millions: int = 150
    reported_savings_ar: str = "150 مليون دولار"
    reported_savings_short_ar: str = "150 مليون"

    # Official decision references (Cabinet Decision 590 vs cited 950)
    cabinet_decision_number: int = 590
    cabinet_decision_ar: str = "590"
    cited_decision_number: int = 950
    cited_decision_ar: str = "950"

    # Canonical chapter-level figures bound across all 14 shot modules
    ndc_launch_ar: str = "آب 2023"
    feasibility_study_pages: int = 133
    feasibility_study_pages_ar: str = "133 صفحة"
    merged_entities_count: int = 5
    merged_entities_count_ar: str = "5"
    ministry_fields_count: int = 7
    ministry_fields_count_ar: str = "7"
    science_merger_year: int = 2015
    science_merger_year_ar: str = "2015"
    science_no_law_years: int = 9
    science_no_law_years_ar: str = "9 سنين"
    qi_local_commission_pct: str = "1%"
    qi_intl_commission_low_pct: str = "2%"
    qi_intl_commission_high_pct: str = "2.75%"
    qi_txn_cap_iqd_ar: str = "50,000 د.ع"
    qi_small_ticket_threshold_ar: str = "5,000 د.ع"
    data_center_outage_target_pct: str = "0%"
    esign_law_gap_years_ar: str = "13 سنة"
    esign_law_span_ar: str = "2012 – 2025"
    hundred_day_plan_ar: str = "100 يوم"
    hundred_day_plan_announced_date_ar: str = "18 تشرين الثاني 2026"
    hundred_day_plan_announced_label_ar: str = "إعلان الخطة"

    # Audited shot-level canonical claims, dates, issuers, group names, and Category B caveats
    profit_tax_margin_scenario_label_ar: str = "ضريبة سيناريو الهامش"
    profit_tax_margin_scenario_full_ar: str = "ضريبة سيناريو الهامش: 84 إلى 168 مليون دولار"
    study_start_approx_date_ar: str = "أيار 2025 (تقديراً)"
    study_start_approx_label_ar: str = "بداية غير موثقة"
    parliament_vote_date_ar: str = "15 تشرين الأول 2026"
    ministry_group_money_services_ar: str = "فلوس وخدمات"
    ministry_group_tech_ar: str = "تقنية"
    ministry_group_protection_ar: str = "حماية"
    directorate_standalone_option_ar: str = "كل مجال دائرة وحدها؟"
    directorate_merged_option_ar: str = "لو مدموج ويا غيره؟"
    directorate_structure_caveat_ar: str = "بلا هيكل رسمي منشور"
    dispute_mechanism_caveat_ar: str = "آلية مو منشورة بوضوح"
    dispute_protection_hedged_ar: str = "حماية مو منشورة بوضوح"
    esign_instructions_issuer_ar: str = "صدرت عن وزارة الاتصالات وحدها"
    esign_instructions_date_ar: str = "19 أيار 2025"
    esign_instructions_number_ar: str = "رقم 1 لسنة 2025"
    jordan_trc_caveat_ar: str = "مع هيئة تنظيم اتصالات مستقلة"
    verdict_no_law_ar: str = "بلا قانون خاص"
    verdict_no_announced_cost_ar: str = "بلا كلفة معلنة"
    verdict_no_settled_authority_ar: str = "بلا صلاحيات محسومة"

EPISODE_FACTS: EpisodeFacts = EpisodeFacts()

# Exported canonical constants for direct import
ECOMMERCE_SALES_AR: str = EPISODE_FACTS.ecommerce_sales_ar

PROFIT_TAX_RANGE_AR: str = EPISODE_FACTS.profit_tax_range_ar

GTMI_IRAQ_SCORE: float = EPISODE_FACTS.gtmi_iraq_score
GTMI_SAUDI_SCORE: float = EPISODE_FACTS.gtmi_saudi_score
GTMI_SAUDI_SCORE_AR: str = EPISODE_FACTS.gtmi_saudi_score_ar
GTMI_JORDAN_SCORE: float = EPISODE_FACTS.gtmi_jordan_score
GTMI_JORDAN_SCORE_AR: str = EPISODE_FACTS.gtmi_jordan_score_ar
GTMI_ECONOMIES_COUNT_AR: str = EPISODE_FACTS.gtmi_economies_count_ar
GTMI_SCALE_LABEL_AR: str = EPISODE_FACTS.gtmi_scale_label_ar
GTMI_SAUDI_GROUP_LABEL_AR: str = EPISODE_FACTS.gtmi_saudi_group_label_ar
GTMI_JORDAN_GROUP_LABEL_AR: str = EPISODE_FACTS.gtmi_jordan_group_label_ar
GTMI_IRAQ_GROUP_LABEL_AR: str = EPISODE_FACTS.gtmi_iraq_group_label_ar
JORDAN_FORMER_MINISTRY_NAME_AR: str = EPISODE_FACTS.jordan_former_ministry_name_ar
JORDAN_CURRENT_MINISTRY_NAME_AR: str = EPISODE_FACTS.jordan_current_ministry_name_ar
MUDHER_SALIH_TITLE_AR: str = EPISODE_FACTS.mudher_salih_title_ar
MUSTAFA_SANAD_TITLE_AR: str = EPISODE_FACTS.mustafa_sanad_title_ar
TAX_BASIS_HEDGED_STRIP_AR: str = EPISODE_FACTS.tax_basis_hedged_strip_ar
DATA_GOVERNANCE_COMMITTEE_AR: str = EPISODE_FACTS.data_governance_committee_ar
DATA_GOVERNANCE_FRAMEWORK_AR: str = EPISODE_FACTS.data_governance_framework_ar
ALDARRAJI_ADVISOR_TENURE_AR: str = EPISODE_FACTS.aldarraji_advisor_tenure_ar

CBI_OFFICIAL_RATE_2025_IQD: int = EPISODE_FACTS.cbi_official_rate_2025_iqd
CBI_OFFICIAL_RATE_2025_AR: str = EPISODE_FACTS.cbi_official_rate_2025_ar

NON_OIL_REVENUE_IQD_TRILLIONS: float = EPISODE_FACTS.non_oil_revenue_iqd_trillions
NON_OIL_REVENUE_USD_BILLIONS: float = EPISODE_FACTS.non_oil_revenue_usd_billions

RESEARCH_AUTHORITY_STAFF_APPROX: int = EPISODE_FACTS.research_authority_staff_approx
RESEARCH_AUTHORITY_STAFF_AR: str = EPISODE_FACTS.research_authority_staff_ar
RESEARCH_AUTHORITY_STAFF_CAVEAT_AR: str = EPISODE_FACTS.research_authority_staff_caveat_ar
RESEARCH_AUTHORITY_STAFF_FULL_AR: str = EPISODE_FACTS.research_authority_staff_full_ar
RESEARCH_AUTHORITY_STAFF_EN: str = EPISODE_FACTS.research_authority_staff_en

DRAFT_LAW_DEADLINE_CAVEAT_AR: str = EPISODE_FACTS.draft_law_deadline_caveat_ar
DRAFT_LAW_DEADLINE_FULL_AR: str = EPISODE_FACTS.draft_law_deadline_full_ar
MERGED_ENTITIES_CAVEAT_AR: str = EPISODE_FACTS.merged_entities_caveat_ar
MERGED_ENTITIES_FULL_AR: str = EPISODE_FACTS.merged_entities_full_ar

BUDGET_2027_ARTICLE19_TITLE_AR: str = EPISODE_FACTS.budget_2027_article19_title_ar
BUDGET_2027_CABINET_SESSION_STATUS_AR: str = EPISODE_FACTS.budget_2027_cabinet_session_status_ar
BUDGET_2027_UNVOTED_SHORT_AR: str = EPISODE_FACTS.budget_2027_unvoted_short_ar

CANONICAL_MINISTRY_NAME_AR: str = EPISODE_FACTS.canonical_ministry_name_ar

CABINET_DECISION_AR: str = EPISODE_FACTS.cabinet_decision_ar
CITED_DECISION_AR: str = EPISODE_FACTS.cited_decision_ar

MERGED_ENTITIES_COUNT: int = EPISODE_FACTS.merged_entities_count
MERGED_ENTITIES_COUNT_AR: str = EPISODE_FACTS.merged_entities_count_ar
SCIENCE_MERGER_YEAR: int = EPISODE_FACTS.science_merger_year
SCIENCE_MERGER_YEAR_AR: str = EPISODE_FACTS.science_merger_year_ar
HUNDRED_DAY_PLAN_AR: str = EPISODE_FACTS.hundred_day_plan_ar
HUNDRED_DAY_PLAN_ANNOUNCED_DATE_AR: str = EPISODE_FACTS.hundred_day_plan_announced_date_ar

PROFIT_TAX_MARGIN_SCENARIO_LABEL_AR: str = EPISODE_FACTS.profit_tax_margin_scenario_label_ar
PROFIT_TAX_MARGIN_SCENARIO_FULL_AR: str = EPISODE_FACTS.profit_tax_margin_scenario_full_ar
STUDY_START_APPROX_DATE_AR: str = EPISODE_FACTS.study_start_approx_date_ar
STUDY_START_APPROX_LABEL_AR: str = EPISODE_FACTS.study_start_approx_label_ar
PARLIAMENT_VOTE_DATE_AR: str = EPISODE_FACTS.parliament_vote_date_ar
MINISTRY_GROUP_MONEY_SERVICES_AR: str = EPISODE_FACTS.ministry_group_money_services_ar
DIRECTORATE_STANDALONE_OPTION_AR: str = EPISODE_FACTS.directorate_standalone_option_ar
DIRECTORATE_MERGED_OPTION_AR: str = EPISODE_FACTS.directorate_merged_option_ar
DISPUTE_MECHANISM_CAVEAT_AR: str = EPISODE_FACTS.dispute_mechanism_caveat_ar
DISPUTE_PROTECTION_HEDGED_AR: str = EPISODE_FACTS.dispute_protection_hedged_ar
ESIGN_INSTRUCTIONS_ISSUER_AR: str = EPISODE_FACTS.esign_instructions_issuer_ar
JORDAN_TRC_CAVEAT_AR: str = EPISODE_FACTS.jordan_trc_caveat_ar
VERDICT_NO_ANNOUNCED_COST_AR: str = EPISODE_FACTS.verdict_no_announced_cost_ar
VERDICT_NO_SETTLED_AUTHORITY_AR: str = EPISODE_FACTS.verdict_no_settled_authority_ar

# Pre-Round-36 stale figures strictly forbidden across chapters, captions, and thumbnails
STALE_FIGURES_FORBIDDEN: tuple[str, ...] = (
    "5.5 مليار",
    "82.5 مليون",
    "5.5B",
    "82.5M",
    "٥ مليارات",
    "٨٢ مليون",
)

def find_stale_figures(text: str) -> list[str]:
    """Return any forbidden stale pre-round-36 figure strings detected in `text`."""
    raw = str(text or "")
    return [tok for tok in STALE_FIGURES_FORBIDDEN if tok in raw]


VERIFIED_EPISODE_PCT_ALLOWLIST: frozenset[str] = frozenset(
    {
        "0%",
        "0.5%",
        "1%",
        "2%",
        "2.75%",
        "6%",
        "10%",
        "15%",
        "20%",
        "21%",
        "43.6%",
        "56.4%",
        "79%",
        "80%",
        "88%",
        "94%",
        "100%",
    }
)
FORBIDDEN_GTMI_PCT_RE = re.compile(r"\b(?:46\.42?|99\.64|91\.40?)\s*[%٪]")
_SHOT_PCT_LITERAL_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*[%٪]")
_ASSET_EXT_RE = re.compile(r"\.(?:jpg|jpeg|png|svg|webp|mp4|wav|json)$", re.IGNORECASE)


def find_gtmi_pct_violations(text: str) -> list[str]:
    """Return any GTMI 0-100 index scores erroneously labeled with a percent sign in `text`."""
    return [m.group(0) for m in FORBIDDEN_GTMI_PCT_RE.finditer(str(text or ""))]


def audit_shot_file_facts(sf_name: str, str_constants) -> list[str]:
    """Episode-scoped file-level fact checks (misleading beat tags, GTMI % units, and uncaveated Category B literals)."""
    violations: list[str] = []
    for node in str_constants:
        val = node.value
        lineno = getattr(node, "lineno", 0)
        if val == "s52.published":
            violations.append(
                f"{sf_name}:{lineno}: misleading 's52.published' beat tag on unpublished Decision 590"
            )
        for gtmi_pct in find_gtmi_pct_violations(val):
            violations.append(
                f"{sf_name}:{lineno}: GTMI index score must not carry '%' unit ({gtmi_pct!r} in {val!r})"
            )
        for m in re.finditer(r"\b4,?000\b", val):
            prefix = val[max(0, m.start() - 12) : m.start()]
            if (
                "~" not in prefix
                and "حوالي" not in prefix
                and "نحو" not in prefix
                and "تقريباً" not in prefix
                and not re.search(r"\b(?:about|approx|est\.?|nearly)\b", prefix, re.IGNORECASE)
            ):
                violations.append(f"{sf_name}:{lineno}: uncaveated Category B '4,000' literal {val!r}")
    return violations


def _audit_audited_nine_shot_parity(
    sf_name: str,
    cls_name: str,
    cls_lineno: int,
    str_constants: list[tuple[int, str]],
    names: set[str],
    joined_text: str,
) -> list[str]:
    """Declarative AST parity checks for the nine audited Round 36 shots and S29 plate ban."""
    hits: list[str] = []
    loc = f"{sf_name}:{cls_lineno} ({cls_name})"
    if "غير مُصوَّتة" in joined_text or "غير مصوتة" in joined_text:
        hits.append(f"{loc}: ungrammatical Arabic 'غير مصوتة'; bind BUDGET_2027_UNVOTED_SHORT_AR ('لم تُصوَّت بعد')")
    if cls_name == "S29TheMath":
        if "kirkuk_bazaar.jpg" in joined_text:
            hits.append(f"{loc}: banned off-subject plate 'kirkuk_bazaar.jpg' on S29TheMath; use a verified financial/e-commerce plate")
        has_margin = bool(names & {"PROFIT_TAX_MARGIN_SCENARIO_LABEL_AR", "PROFIT_TAX_MARGIN_SCENARIO_FULL_AR"}) or "ضريبة سيناريو الهامش" in joined_text
        if "ضريبة الأرباح الواقعية" in joined_text or not has_margin:
            hits.append(f"{loc}: S29TheMath must frame $84M-$168M as a hypothetical margin scenario ('ضريبة سيناريو الهامش')")
    elif cls_name == "S37Timeline":
        has_approx = bool(names & {"STUDY_START_APPROX_DATE_AR", "STUDY_START_APPROX_LABEL_AR"}) or any(
            k in joined_text for k in ("تقديراً", "تقديرا", "غير موثق", "تقريباً")
        )
        if not has_approx:
            hits.append(f"{loc}: S37Timeline must mark study start as unverified/approximate (STUDY_START_APPROX_DATE_AR)")
        if "تشرين 2026" in joined_text or not ("PARLIAMENT_VOTE_DATE_AR" in names or "15 تشرين الأول 2026" in joined_text):
            hits.append(f"{loc}: S37Timeline has ambiguous parliament vote date; bind PARLIAMENT_VOTE_DATE_AR ('15 تشرين الأول 2026')")
    elif cls_name == "S53EBudgetSessionDates":
        if not (bool(names & {"BUDGET_2027_UNVOTED_SHORT_AR", "BUDGET_2027_CABINET_SESSION_STATUS_AR"}) or "لم تُصوَّت بعد" in joined_text):
            hits.append(f"{loc}: S53EBudgetSessionDates missing grammatical 'لم تُصوَّت بعد' status")
    elif cls_name == "S55SevenDirectorates":
        if "المالية" in joined_text or not ("MINISTRY_GROUP_MONEY_SERVICES_AR" in names or "فلوس وخدمات" in joined_text):
            hits.append(f"{loc}: S55SevenDirectorates must name group one 'فلوس وخدمات' instead of 'المالية'")
    elif cls_name == "S60StandaloneOrMerged":
        has_split = any(k in joined_text for k in ("الذكاء والأمن السيبراني", "البيانات والابتكار", "جهات قائمة"))
        has_q = bool(names & {"DIRECTORATE_STANDALONE_OPTION_AR", "DIRECTORATE_MERGED_OPTION_AR"}) or ("دائرة وحدها" in joined_text and "مدموج" in joined_text)
        if has_split or not has_q:
            hits.append(f"{loc}: S60StandaloneOrMerged must not invent an unverified directorate split")
    elif cls_name == "S83NoDisputeMechanism":
        has_hedged = bool(names & {"DISPUTE_MECHANISM_CAVEAT_AR", "DISPUTE_PROTECTION_HEDGED_AR"}) or "مو منشورة بوضوح" in joined_text
        if "بلا مسار تحكيم" in joined_text or not has_hedged:
            hits.append(f"{loc}: S83NoDisputeMechanism must hedge dispute mechanisms as 'مو منشورة بوضوح'")
    elif cls_name == "S98Instructions2025":
        if not ("ESIGN_INSTRUCTIONS_ISSUER_AR" in names or "الاتصالات" in joined_text):
            hits.append(f"{loc}: S98Instructions2025 omits Ministry of Communications issuer (ESIGN_INSTRUCTIONS_ISSUER_AR)")
    elif cls_name == "S122Verdict":
        if "بلا ميزانية" in joined_text or not ("VERDICT_NO_ANNOUNCED_COST_AR" in names or "بلا كلفة معلنة" in joined_text):
            hits.append(f"{loc}: S122Verdict uses unhedged cost wording ('بلا ميزانية'); bind VERDICT_NO_ANNOUNCED_COST_AR")
        has_bare_auth = any(sval.strip() == "بلا صلاحيات" for _, sval in str_constants)
        if has_bare_auth or not ("VERDICT_NO_SETTLED_AUTHORITY_AR" in names or "بلا صلاحيات محسومة" in joined_text):
            hits.append(f"{loc}: S122Verdict uses unhedged authority wording ('بلا صلاحيات'); bind VERDICT_NO_SETTLED_AUTHORITY_AR")
    return hits


def _audit_scene_fact_parity(
    sf_name: str,
    cls_name: str,
    cls_lineno: int,
    str_constants: list[tuple[int, str]],
    names: set[str],
    joined_text: str,
) -> list[str]:
    """Declarative scene-fact parity gate catching script-to-shot factual contradictions."""
    hits = _audit_audited_nine_shot_parity(sf_name, cls_name, cls_lineno, str_constants, names, joined_text)
    if cls_name == "S114HundredDayPlan" or "خطة المئة يوم" in joined_text:
        if "15 تشرين الأول 2026" in joined_text or "قرار البرلمان" in joined_text:
            hits.append(
                f"{sf_name}:{cls_lineno} ({cls_name}): mismatched 100-day plan date ('15 تشرين الأول 2026' / 'قرار البرلمان'); "
                "bind HUNDRED_DAY_PLAN_ANNOUNCED_DATE_AR ('18 تشرين الثاني 2026') from episode_facts.py"
            )
    if "يختلف كلياً" in joined_text or "يختلف كليا" in joined_text:
        hits.append(
            f"{sf_name}:{cls_lineno} ({cls_name}): unhedged tax basis phrasing ('يختلف كلياً'); "
            "bind TAX_BASIS_HEDGED_STRIP_AR ('أساس الحساب ممكن يختلف بين النسبتين') from episode_facts.py"
        )
    if "مظهر محمد صالح" in joined_text and "المستشار الاقتصادي" in joined_text:
        hits.append(
            f"{sf_name}:{cls_lineno} ({cls_name}): wrong title 'المستشار الاقتصادي' for Mudher Mohammed Salih; "
            "bind MUDHER_SALIH_TITLE_AR ('المستشار المالي لرئيس الوزراء') from episode_facts.py"
        )
    if "النائب مصطفى سند" in joined_text:
        hits.append(
            f"{sf_name}:{cls_lineno} ({cls_name}): outdated title 'النائب مصطفى سند' for Minister of Communications Mustafa Sanad; "
            "bind MUSTAFA_SANAD_TITLE_AR ('وزير الاتصالات مصطفى سند') from episode_facts.py"
        )
    if "الفئة B" in joined_text and ("العراق" in joined_text or "GTMI_IRAQ_SCORE" in names):
        hits.append(
            f"{sf_name}:{cls_lineno} ({cls_name}): wrong GTMI 2025 group 'الفئة B' paired with Iraq/GTMI_IRAQ_SCORE; "
            "bind GTMI_IRAQ_GROUP_LABEL_AR ('العراق · الفئة C') from episode_facts.py"
        )
    if cls_name == "S109JordanOneEntity":
        has_former = "JORDAN_FORMER_MINISTRY_NAME_AR" in names or "وزارة الاتصالات وتكنولوجيا المعلومات" in joined_text
        has_current = "JORDAN_CURRENT_MINISTRY_NAME_AR" in names or "وزارة الاقتصاد الرقمي والريادة" in joined_text
        has_trc_caveat = "JORDAN_TRC_CAVEAT_AR" in names or "هيئة تنظيم اتصالات مستقلة" in joined_text
        if "تحويل الاتصالات" in joined_text or not has_former:
            hits.append(
                f"{sf_name}:{cls_lineno} ({cls_name}): incomplete Jordan former ministry name; "
                "bind JORDAN_FORMER_MINISTRY_NAME_AR ('وزارة الاتصالات وتكنولوجيا المعلومات') from episode_facts.py"
            )
        if not has_current:
            hits.append(
                f"{sf_name}:{cls_lineno} ({cls_name}): incomplete Jordan current ministry name; "
                "bind JORDAN_CURRENT_MINISTRY_NAME_AR ('وزارة الاقتصاد الرقمي والريادة') from episode_facts.py"
            )
        if not has_trc_caveat:
            hits.append(
                f"{sf_name}:{cls_lineno} ({cls_name}): S109JordanOneEntity omits Jordan independent TRC caveat; "
                "bind JORDAN_TRC_CAVEAT_AR ('مع هيئة تنظيم اتصالات مستقلة') from episode_facts.py"
            )
    for lineno, sval in str_constants:
        if re.search(r"197\s+اقتصادا(?!ً)", sval):
            hits.append(
                f"{sf_name}:{lineno} ({cls_name}): missing tanween in '197 اقتصادا' ({sval!r}); "
                "bind GTMI_ECONOMIES_COUNT_AR / GTMI_SCALE_LABEL_AR ('197 اقتصاداً') from episode_facts.py"
            )
    return hits


def audit_shot_class_facts(
    sf_name: str,
    cls_name: str,
    cls_lineno: int,
    names: set[str],
    str_constants: list[tuple[int, str]],
    num_constants: list[tuple[int, int | float]],
    joined_text: str,
) -> list[str]:
    """Episode-scoped shot-class AST audit for iraq-digital-govt facts, caveats, and parity rules."""
    violations: list[str] = []
    for lineno, sval in str_constants:
        if "اللجنة العليا لحوكمة البيانات" in sval:
            violations.append(
                f"{sf_name}:{lineno} ({cls_name}): conflated committee name {sval!r}; "
                "bind DATA_GOVERNANCE_COMMITTEE_AR and DATA_GOVERNANCE_FRAMEWORK_AR from episode_facts.py"
            )

    cls_upper = cls_name.upper()
    if "GTMI" in cls_upper or "SAUDIJORDAN" in cls_upper or "مؤشر النضج" in joined_text or "GTMI_IRAQ_SCORE" in names:
        has_saudi_const = "GTMI_SAUDI_SCORE" in names or "GTMI_SAUDI_SCORE_AR" in names
        has_jordan_const = "GTMI_JORDAN_SCORE" in names or "GTMI_JORDAN_SCORE_AR" in names
        for lineno, num in num_constants:
            if num in (99.64, 99.5) and not has_saudi_const:
                violations.append(f"{sf_name}:{lineno} ({cls_name}): hardcoded GTMI Saudi score {num!r}; bind GTMI_SAUDI_SCORE / GTMI_SAUDI_SCORE_AR from episode_facts.py")
            if num in (91.4, 91.40) and not has_jordan_const:
                violations.append(f"{sf_name}:{lineno} ({cls_name}): hardcoded GTMI Jordan score {num!r}; bind GTMI_JORDAN_SCORE / GTMI_JORDAN_SCORE_AR from episode_facts.py")
        for lineno, sval in str_constants:
            if re.search(r"\b(?:99\.64|99\.5)\b", sval) and not has_saudi_const:
                violations.append(f"{sf_name}:{lineno} ({cls_name}): hardcoded GTMI Saudi score string {sval!r}; bind GTMI_SAUDI_SCORE_AR from episode_facts.py")
            if re.search(r"\b91\.40?\b", sval) and not has_jordan_const:
                violations.append(f"{sf_name}:{lineno} ({cls_name}): hardcoded GTMI Jordan score string {sval!r}; bind GTMI_JORDAN_SCORE_AR from episode_facts.py")
            if "الفئة B" in sval and ("العراق" in sval or "GTMI_IRAQ_SCORE" in names):
                violations.append(f"{sf_name}:{lineno} ({cls_name}): wrong GTMI 2025 Iraq group {sval!r}; bind GTMI_IRAQ_GROUP_LABEL_AR ('العراق · الفئة C') from episode_facts.py")

    if "CBI_OFFICIAL_RATE_2025_AR" not in names and "CBI_OFFICIAL_RATE_2025_IQD" not in names:
        for lineno, sval in str_constants:
            if not _ASSET_EXT_RE.search(sval) and re.search(r"\b1,?310\b", sval):
                violations.append(f"{sf_name}:{lineno} ({cls_name}): hardcoded 2025 CBI rate literal {sval!r}; bind CBI_OFFICIAL_RATE_2025_AR from episode_facts.py")

    if "MERGED2015" in cls_upper or "دمج" in joined_text or "التعليم العالي" in joined_text or "إلغاء الوزارة" in joined_text:
        has_merger_const = "SCIENCE_MERGER_YEAR_AR" in names or "SCIENCE_MERGER_YEAR" in names
        for lineno, sval in str_constants:
            if _ASSET_EXT_RE.search(sval):
                continue
            if "إلغاء الوزارة" in sval and "2016" in sval:
                violations.append(f"{sf_name}:{lineno} ({cls_name}): wrong Science Ministry merger year '2016' in {sval!r}; bind SCIENCE_MERGER_YEAR_AR ('2015') from episode_facts.py")
            elif re.search(r"\b2015\b", sval) and not has_merger_const:
                violations.append(f"{sf_name}:{lineno} ({cls_name}): hardcoded Science Ministry merger year '2015' in {sval!r}; bind SCIENCE_MERGER_YEAR_AR from episode_facts.py")

    for lineno, sval in str_constants:
        if _ASSET_EXT_RE.search(sval):
            continue
        for m in _SHOT_PCT_LITERAL_RE.finditer(sval):
            if f"{m.group(1)}%" not in VERIFIED_EPISODE_PCT_ALLOWLIST:
                violations.append(f"{sf_name}:{lineno} ({cls_name}): unsourced percentage literal {m.group(0)!r} in {sval!r} (must be backed by episode_facts.py or verified episode allowlist)")

    if any(k in joined_text for k in ("غير النفطية", "تريليون دينار")) or bool(names & {"NON_OIL_REVENUE_IQD_TRILLIONS", "NON_OIL_REVENUE_USD_BILLIONS"}):
        for lineno, num in num_constants:
            if num in (11.5, 11500.0, 11500):
                violations.append(
                    f"{sf_name}:{lineno} ({cls_name}): hardcoded non-oil revenue drift literal {num!r}; "
                    "bind NON_OIL_REVENUE_USD_BILLIONS (11.43) from episode_facts.py"
                )
        for lineno, sval in str_constants:
            if re.search(r"\b11\.5\b", sval) or re.search(r"\b11,?500(?:\.0)?\b", sval):
                violations.append(
                    f"{sf_name}:{lineno} ({cls_name}): hardcoded non-oil revenue drift string {sval!r}; "
                    "bind NON_OIL_REVENUE_USD_BILLIONS (11.43) from episode_facts.py"
                )
            if re.search(r"\b15\s+تريليون", sval) or (sval.strip() == "15" and "تريليون دينار" in joined_text):
                violations.append(
                    f"{sf_name}:{lineno} ({cls_name}): hardcoded '15' trillion IQD non-oil revenue; "
                    "bind NON_OIL_REVENUE_IQD_TRILLIONS (14.977) from episode_facts.py"
                )

    caveat_rules = (
        (
            bool(names & {"RESEARCH_AUTHORITY_STAFF_AR", "RESEARCH_AUTHORITY_STAFF_APPROX", "RESEARCH_AUTHORITY_STAFF_EN"})
            or bool(re.search(r"\b4,?000\b", joined_text)),
            bool(names & {"RESEARCH_AUTHORITY_STAFF_CAVEAT_AR", "RESEARCH_AUTHORITY_STAFF_FULL_AR"}) or "بلا جدول ملاك منشور" in joined_text,
            "renders Category B ~4,000 staff claim without RESEARCH_AUTHORITY_STAFF_CAVEAT_AR / 'بلا جدول ملاك منشور'",
        ),
        (
            (("CITED_DECISION_AR" in names or "950" in joined_text) and ("CABINET_DECISION_AR" in names or "590" in joined_text))
            or bool(names & {"MERGED_ENTITIES_COUNT_AR", "MERGED_ENTITIES_COUNT", "MERGED_ENTITIES_FULL_AR"})
            or "5 جهات" in joined_text
            or ("5" in joined_text and ("جهات قائمة" in joined_text or "جهات منقولة" in joined_text)),
            bool(names & {"MERGED_ENTITIES_CAVEAT_AR", "MERGED_ENTITIES_FULL_AR"}) or "قرار غير منشور" in joined_text,
            "renders Category B Decision 590 / merged entities claim without MERGED_ENTITIES_CAVEAT_AR / 'قرار غير منشور'",
        ),
        (
            ("مهلة" in joined_text and ("أشهر" in joined_text or "3" in joined_text)) or ("مسودة" in joined_text and "أشهر" in joined_text),
            bool(names & {"DRAFT_LAW_DEADLINE_CAVEAT_AR", "DRAFT_LAW_DEADLINE_FULL_AR"}) or "بلا مصدر منشور" in joined_text,
            "renders Category B 3-month draft deadline claim without DRAFT_LAW_DEADLINE_CAVEAT_AR / 'بلا مصدر منشور'",
        ),
        (
            "المادة 19" in joined_text or "مادة 19" in joined_text,
            any(k in joined_text for k in ("مسودة", "مشروع", "غير نافذ")) or "BUDGET_2027_ARTICLE19_TITLE_AR" in names,
            "references Article 19 without 'مسودة' / draft qualification",
        ),
        (
            "موازنة 2027" in joined_text and "لحد التسجيل" in joined_text,
            False,
            "stale 'لحد التسجيل' phrasing on 2027 budget (require date-qualified Dec 29 wording)",
        ),
    )
    for triggered, satisfied, msg in caveat_rules:
        if triggered and not satisfied:
            violations.append(f"{sf_name}:{cls_lineno} ({cls_name}): {msg}")

    violations.extend(_audit_scene_fact_parity(sf_name, cls_name, cls_lineno, str_constants, names, joined_text))
    return violations

__all__ = [
    "ALDARRAJI_ADVISOR_TENURE_AR",
    "BUDGET_2027_ARTICLE19_TITLE_AR",
    "BUDGET_2027_CABINET_SESSION_STATUS_AR",
    "BUDGET_2027_UNVOTED_SHORT_AR",
    "CABINET_DECISION_AR",
    "CANONICAL_MINISTRY_NAME_AR",
    "CBI_OFFICIAL_RATE_2025_AR",
    "CBI_OFFICIAL_RATE_2025_IQD",
    "CITED_DECISION_AR",
    "DATA_GOVERNANCE_COMMITTEE_AR",
    "DATA_GOVERNANCE_FRAMEWORK_AR",
    "DIRECTORATE_MERGED_OPTION_AR",
    "DIRECTORATE_STANDALONE_OPTION_AR",
    "DISPUTE_MECHANISM_CAVEAT_AR",
    "DISPUTE_PROTECTION_HEDGED_AR",
    "DRAFT_LAW_DEADLINE_CAVEAT_AR",
    "DRAFT_LAW_DEADLINE_FULL_AR",
    "ECOMMERCE_SALES_AR",
    "EPISODE_FACTS",
    "ESIGN_INSTRUCTIONS_ISSUER_AR",
    "EpisodeFacts",
    "FORBIDDEN_GTMI_PCT_RE",
    "GTMI_ECONOMIES_COUNT_AR",
    "GTMI_IRAQ_GROUP_LABEL_AR",
    "GTMI_IRAQ_SCORE",
    "GTMI_JORDAN_GROUP_LABEL_AR",
    "GTMI_JORDAN_SCORE",
    "GTMI_JORDAN_SCORE_AR",
    "GTMI_SAUDI_GROUP_LABEL_AR",
    "GTMI_SAUDI_SCORE",
    "GTMI_SAUDI_SCORE_AR",
    "GTMI_SCALE_LABEL_AR",
    "HUNDRED_DAY_PLAN_ANNOUNCED_DATE_AR",
    "HUNDRED_DAY_PLAN_AR",
    "JORDAN_CURRENT_MINISTRY_NAME_AR",
    "JORDAN_FORMER_MINISTRY_NAME_AR",
    "JORDAN_TRC_CAVEAT_AR",
    "MERGED_ENTITIES_CAVEAT_AR",
    "MERGED_ENTITIES_COUNT",
    "MERGED_ENTITIES_COUNT_AR",
    "MERGED_ENTITIES_FULL_AR",
    "MINISTRY_GROUP_MONEY_SERVICES_AR",
    "MUDHER_SALIH_TITLE_AR",
    "MUSTAFA_SANAD_TITLE_AR",
    "NON_OIL_REVENUE_IQD_TRILLIONS",
    "NON_OIL_REVENUE_USD_BILLIONS",
    "PARLIAMENT_VOTE_DATE_AR",
    "PROFIT_TAX_MARGIN_SCENARIO_FULL_AR",
    "PROFIT_TAX_MARGIN_SCENARIO_LABEL_AR",
    "PROFIT_TAX_RANGE_AR",
    "RESEARCH_AUTHORITY_STAFF_APPROX",
    "RESEARCH_AUTHORITY_STAFF_AR",
    "RESEARCH_AUTHORITY_STAFF_CAVEAT_AR",
    "RESEARCH_AUTHORITY_STAFF_EN",
    "RESEARCH_AUTHORITY_STAFF_FULL_AR",
    "SCIENCE_MERGER_YEAR",
    "SCIENCE_MERGER_YEAR_AR",
    "STALE_FIGURES_FORBIDDEN",
    "STUDY_START_APPROX_DATE_AR",
    "STUDY_START_APPROX_LABEL_AR",
    "TAX_BASIS_HEDGED_STRIP_AR",
    "VERDICT_NO_ANNOUNCED_COST_AR",
    "VERDICT_NO_SETTLED_AUTHORITY_AR",
    "VERIFIED_EPISODE_PCT_ALLOWLIST",
    "audit_shot_class_facts",
    "audit_shot_file_facts",
    "find_gtmi_pct_violations",
    "find_stale_figures",
]
