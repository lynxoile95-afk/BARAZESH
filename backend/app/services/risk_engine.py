from __future__ import annotations

from typing import Any


DEFAULT_RISK_THRESHOLDS = {
    "low_max": 39,
    "medium_max": 69,
    "deadline_proximity_weight": 10,
    "low_confidence_field_weight": 8,
}


def calculate_risk_score(
    enriched_discrepancies: list[dict[str, Any]],
    approaching_or_overdue_deadlines: list[dict[str, Any]],
    unverified_low_confidence_count: int,
    thresholds: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Calculates Trade Risk Score (0-100), band level, itemized breakdown,
    plain-language explanation, and customs clearance impact warning.
    """
    cfg = {**DEFAULT_RISK_THRESHOLDS, **(thresholds or {})}
    breakdown: list[dict[str, Any]] = []
    raw_total = 0

    for disc in enriched_discrepancies:
        pts = int(disc.get("risk_points") or 10)
        raw_total += pts
        breakdown.append({
            "category": disc["rule_code"],
            "field_key": disc["field_key"],
            "severity": disc["severity"],
            "points": pts,
            "label_fa": disc["title_fa"],
            "label_en": disc["title_en"],
            "detail_fa": disc["description_fa"],
            "detail_en": disc["description_en"],
        })

    if approaching_or_overdue_deadlines:
        dl_pts = int(cfg.get("deadline_proximity_weight", 10))
        raw_total += dl_pts
        dl_titles_fa = "، ".join(d["title_fa"] for d in approaching_or_overdue_deadlines[:2])
        dl_titles_en = ", ".join(d["title_en"] for d in approaching_or_overdue_deadlines[:2])
        breakdown.append({
            "category": "DEADLINE_PROXIMITY",
            "field_key": "timeline",
            "severity": "major",
            "points": dl_pts,
            "label_fa": "نزدیکی به مهلت قانونی / تأخیر مرحله زنجیره تأمین",
            "label_en": "Approaching or Overdue Trade Milestone Deadline",
            "detail_fa": f"مراحل نیازمند اقدام فوری: {dl_titles_fa}.",
            "detail_en": f"Milestones requiring urgent attention: {dl_titles_en}.",
        })

    if unverified_low_confidence_count > 0:
        lc_pts = int(cfg.get("low_confidence_field_weight", 8))
        raw_total += lc_pts
        breakdown.append({
            "category": "LOW_CONFIDENCE_FIELDS",
            "field_key": "ocr_confidence",
            "severity": "minor",
            "points": lc_pts,
            "label_fa": f"{unverified_low_confidence_count} فیلد استخراجی با اطمینان پایین بدون تأیید دستی",
            "label_en": f"{unverified_low_confidence_count} low-confidence extracted field(s) awaiting manual verification",
            "detail_fa": "فیلدهای با اطمینان کمتر از ۸۰٪ باید پیش از ارسال توسط کارشناس بازبینی شوند.",
            "detail_en": "Fields extracted with <80% confidence require specialist sign-off prior to submission.",
        })

    total_score = max(0, min(100, raw_total))
    low_max = int(cfg.get("low_max", 39))
    medium_max = int(cfg.get("medium_max", 69))

    if total_score <= low_max:
        level = "low"
    elif total_score <= medium_max:
        level = "medium"
    else:
        level = "high"

    high_risk_points_count = sum(
        1 for b in breakdown if b["severity"] in ("critical", "major")
    )

    if not breakdown:
        explanation_fa = (
            "تمامی فیلدهای کلیدی بین اسناد بارگذاری‌شده (وزن، کد تعرفه، ارزش، شرایط تحویل و طرفین) "
            "در محدوده تلرانس مجاز با هم مطابقت دارند و هیچ مهلت بحرانی در معرض انقضا نیست."
        )
        explanation_en = (
            "All key trade fields across uploaded documents (weight, HS code, value, Incoterms, and parties) "
            "match within configured tolerances with no imminent deadline bottlenecks."
        )
        clearance_warning_fa = (
            "پرونده فاقد نقطه پرریسک باز است و از نظر انطباق اسنادی آماده ارسال به گمرک و بانک عامل می‌باشد."
        )
        clearance_warning_en = (
            "Zero open high-risk points detected. Case is documentarily clear for customs and LC submission."
        )
    else:
        reasons_fa = "؛ ".join(f"{b['label_fa']} (+{b['points']})" for b in breakdown)
        reasons_en = "; ".join(f"{b['label_en']} (+{b['points']})" for b in breakdown)
        explanation_fa = f"چرا این امتیاز ({total_score} از ۱۰۰)؟ این امتیاز حاصل جمع عوامل زیر است: {reasons_fa}."
        explanation_en = f"Why {total_score}/100? Calculated from the following risk drivers: {reasons_en}."

        # Specific customs clearance consequences based on categories present
        impacts_fa: list[str] = []
        impacts_en: list[str] = []
        cats = {b["category"] for b in breakdown}
        if "HS_CODE_CONSISTENCY" in cats:
            impacts_fa.append("هدایت اظهارنامه به مسیر قرمز گمرکی و احتمال جریمه کسر دریافتی تعرفه")
            impacts_en.append("Red-channel customs inspection routing and potential tariff reclassification penalty")
        if "GROSS_WEIGHT_CONSISTENCY" in cats or "NET_WEIGHT_CONSISTENCY" in cats:
            impacts_fa.append("توقف باسکول و توزین مجدد در بندر مقصد به همراه هزینه دموراژ (حق توقف کانتینر/کشتی)")
            impacts_en.append("Port weighbridge hold, mandatory re-weighing, and vessel/container demurrage charges")
        if "TOTAL_VALUE_CONSISTENCY" in cats:
            impacts_fa.append("رد اسناد در بانک کارگزار (Discrepancy اعتبار اسنادی) و تأخیر در تخصیص/تسویه ارز")
            impacts_en.append("Documentary credit (LC) bank rejection and FX settlement/customs valuation hold")
        if "MANDATORY_DOCUMENTS_COMPLETENESS" in cats:
            impacts_fa.append("عدم امکان ثبت نهایی اظهارنامه و صدور قبض انبار الکترونیک ترخیص")
            impacts_en.append("Inability to lodge final customs declaration or obtain cargo release order")
        if not impacts_fa:
            impacts_fa.append("تأخیر در تطبیق شکلی اسناد هنگام بررسی کارشناس گمرک")
            impacts_en.append("Administrative review delay during customs documentary verification")

        n_pts = max(1, high_risk_points_count)
        clearance_warning_fa = (
            f"اگر پرونده با این وضعیت ارسال شود، {n_pts} نقطه پرریسک دارد. "
            f"اثر احتمالی بر ترخیص کالا: {'، '.join(impacts_fa)}."
        )
        clearance_warning_en = (
            f"If submitted in its current state, this case carries {n_pts} high-risk point(s). "
            f"Probable customs clearance impact: {'; '.join(impacts_en)}."
        )

    return {
        "total_score": total_score,
        "level": level,
        "breakdown": breakdown,
        "explanation_fa": explanation_fa,
        "explanation_en": explanation_en,
        "clearance_warning_fa": clearance_warning_fa,
        "clearance_warning_en": clearance_warning_en,
        "high_risk_points_count": high_risk_points_count,
        "thresholds_json": cfg,
    }
