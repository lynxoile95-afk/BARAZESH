from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
import re
from typing import Any

from ..security import normalize_digits
from .extraction_engine import DOC_TYPE_LABELS, FIELD_DEFINITIONS


WEIGHT_TO_KG: dict[str, float] = {
    "kg": 1.0,
    "kgs": 1.0,
    "kilogram": 1.0,
    "kilograms": 1.0,
    "mt": 1000.0,
    "ton": 1000.0,
    "tons": 1000.0,
    "tonne": 1000.0,
    "tonnes": 1000.0,
    "lb": 0.45359237,
    "lbs": 0.45359237,
    "g": 0.001,
}

DEFAULT_FX_TO_USD: dict[str, float] = {
    "USD": 1.0,
    "EUR": 1.08,
    "AED": 0.272294,
    "CNY": 0.1385,
    "IRR": 0.0000015,
}


DEFAULT_RULES: list[dict[str, Any]] = [
    {
        "code": "GROSS_WEIGHT_CONSISTENCY",
        "name_fa": "تطبیق وزن ناخالص بین اسناد",
        "name_en": "Gross Weight Cross-Document Consistency",
        "description_fa": "مقایسه وزن ناخالص (با تبدیل خودکار تن/کیلوگرم) بین Invoice، Packing List، بارنامه و قرارداد با تلرانس مجاز.",
        "description_en": "Compares gross weight (with automatic kg/MT conversion) across Invoice, Packing List, B/L, and Contract within configured tolerance.",
        "target_fields": ["gross_weight"],
        "target_doc_types": ["invoice", "packing_list", "bill_of_lading", "contract", "permit"],
        "comparison_type": "numeric_tolerance",
        "tolerance": 0.005,  # 0.5%
        "severity": "critical",
        "risk_weight": 20,
        "is_active": True,
        "config_json": {"base_unit": "kg"},
    },
    {
        "code": "HS_CODE_CONSISTENCY",
        "name_fa": "تطبیق کد تعرفه گمرکی (HS Code)",
        "name_en": "HS Tariff Code Consistency",
        "description_fa": "بررسی یکسان بودن کد تعرفه گمرکی کالا در تمامی اسناد بازرگانی و مجوزها.",
        "description_en": "Verifies exact tariff classification code alignment across all trade and customs documents.",
        "target_fields": ["hs_code"],
        "target_doc_types": ["invoice", "packing_list", "bill_of_lading", "contract", "permit"],
        "comparison_type": "exact_normalized",
        "tolerance": 0.0,
        "severity": "critical",
        "risk_weight": 25,
        "is_active": True,
        "config_json": {"compare_digits": 6},
    },
    {
        "code": "TOTAL_VALUE_CONSISTENCY",
        "name_fa": "تطبیق ارزش تجاری و ارز",
        "name_en": "Commercial Value & Currency Consistency",
        "description_fa": "مقایسه مبلغ کل معامله پس از تبدیل نرخ ارز بین فاکتور، قرارداد و مجوز ثبت سفارش.",
        "description_en": "Compares total commercial value (with FX normalization) across Invoice, Contract, and Permit.",
        "target_fields": ["total_value"],
        "target_doc_types": ["invoice", "contract", "permit"],
        "comparison_type": "currency_tolerance",
        "tolerance": 0.002,  # 0.2%
        "severity": "critical",
        "risk_weight": 20,
        "is_active": True,
        "config_json": {"fx_to_usd": DEFAULT_FX_TO_USD},
    },
    {
        "code": "MANDATORY_DOCUMENTS_COMPLETENESS",
        "name_fa": "تکمیل بودن اسناد الزامی پرونده",
        "name_en": "Mandatory Core Documents Completeness",
        "description_fa": "بررسی وجود حداقل سه سند پایه (Invoice، Packing List و Bill of Lading) پیش از ارسال پرونده.",
        "description_en": "Checks presence of mandatory core documents (Invoice, Packing List, Bill of Lading) prior to submission.",
        "target_fields": ["document_number"],
        "target_doc_types": ["invoice", "packing_list", "bill_of_lading"],
        "comparison_type": "completeness",
        "tolerance": 0.0,
        "severity": "major",
        "risk_weight": 15,
        "is_active": True,
        "config_json": {"required_docs": ["invoice", "packing_list", "bill_of_lading"]},
    },
    {
        "code": "NET_WEIGHT_CONSISTENCY",
        "name_fa": "تطبیق وزن خالص",
        "name_en": "Net Weight Consistency",
        "description_fa": "مقایسه وزن خالص محموله بین فاکتور تجاری، لیست عدل‌بندی و بارنامه.",
        "description_en": "Compares net cargo weight across Invoice, Packing List, and Bill of Lading.",
        "target_fields": ["net_weight"],
        "target_doc_types": ["invoice", "packing_list", "bill_of_lading"],
        "comparison_type": "numeric_tolerance",
        "tolerance": 0.005,
        "severity": "major",
        "risk_weight": 12,
        "is_active": True,
        "config_json": {"base_unit": "kg"},
    },
    {
        "code": "QUANTITY_CONSISTENCY",
        "name_fa": "تطبیق مقدار / تعداد کالا",
        "name_en": "Quantity Consistency",
        "description_fa": "مقایسه مقدار یا تعداد بسته‌بندی در اسناد حمل و فروش.",
        "description_en": "Compares shipment quantity across commercial and transport documents.",
        "target_fields": ["quantity"],
        "target_doc_types": ["invoice", "packing_list", "bill_of_lading", "contract"],
        "comparison_type": "numeric_tolerance",
        "tolerance": 0.002,
        "severity": "major",
        "risk_weight": 12,
        "is_active": True,
        "config_json": {"base_unit": "kg"},
    },
    {
        "code": "INCOTERMS_CONSISTENCY",
        "name_fa": "تطبیق شرایط تحویل (Incoterms)",
        "name_en": "Incoterms Alignment",
        "description_fa": "یکسان بودن قاعده اینکوترمز (FOB، CFR، CIF و...) بین فاکتور، قرارداد و مجوز.",
        "description_en": "Ensures Incoterms rule matches across Invoice, Contract, and Permit.",
        "target_fields": ["incoterms"],
        "target_doc_types": ["invoice", "contract", "permit"],
        "comparison_type": "exact_normalized",
        "tolerance": 0.0,
        "severity": "major",
        "risk_weight": 10,
        "is_active": True,
        "config_json": {},
    },
    {
        "code": "PORTS_CONSISTENCY",
        "name_fa": "تطبیق بندر مبدأ و مقصد",
        "name_en": "Port of Loading & Discharge Consistency",
        "description_fa": "بررسی هم‌خوانی بندر بارگیری و بندر تخلیه بین بارنامه، فاکتور و مجوز گمرکی.",
        "description_en": "Verifies Port of Loading and Port of Discharge match across B/L, Invoice, and Permit.",
        "target_fields": ["port_of_loading", "port_of_discharge"],
        "target_doc_types": ["invoice", "bill_of_lading", "permit", "contract"],
        "comparison_type": "fuzzy_entity",
        "tolerance": 0.22,
        "severity": "major",
        "risk_weight": 15,
        "is_active": True,
        "config_json": {},
    },
    {
        "code": "PARTIES_CONSISTENCY",
        "name_fa": "تطبیق مشخصات فروشنده و خریدار",
        "name_en": "Seller & Buyer Entity Consistency",
        "description_fa": "بررسی تطابق نام طرفین تجاری در تمامی اسناد پرونده.",
        "description_en": "Checks Seller and Buyer legal entity names across all documents.",
        "target_fields": ["seller", "buyer"],
        "target_doc_types": ["invoice", "packing_list", "bill_of_lading", "contract", "permit"],
        "comparison_type": "fuzzy_entity",
        "tolerance": 0.25,
        "severity": "minor",
        "risk_weight": 8,
        "is_active": True,
        "config_json": {},
    },
]


@dataclass
class FieldSnapshot:
    doc_type: str
    field_key: str
    value: str
    normalized_value: str | None
    unit: str | None
    confidence: float
    manually_verified: bool
    currency_hint: str | None = None


@dataclass
class DetectedDiscrepancy:
    rule_code: str
    field_key: str
    title_fa: str
    title_en: str
    description_fa: str
    description_en: str
    severity: str
    documents_involved: list[str]
    values_by_doc: dict[str, Any]
    diff_percent: float | None
    outlier_doc_type: str | None
    consensus_value: str | None
    risk_points: int


def parse_float(val: str | None) -> float | None:
    if val is None:
        return None
    cleaned = normalize_digits(str(val)).replace(",", "").strip()
    m = re.search(r"[-+]?\d+(?:\.\d+)?", cleaned)
    if not m:
        return None
    try:
        return float(m.group(0))
    except ValueError:
        return None


def convert_to_base_numeric(field_key: str, raw_val: str, unit: str | None) -> tuple[float | None, str]:
    num = parse_float(raw_val)
    if num is None:
        return None, unit or ""

    # Detect inline unit if `unit` wasn't separated
    u = (unit or "").strip().lower()
    if not u:
        m = re.search(r"\b(kg|kgs|mt|tons?|tonnes?|lbs?|g)\b", raw_val, re.I)
        if m:
            u = m.group(1).lower()

    if field_key in ("gross_weight", "net_weight") or (field_key == "quantity" and u in WEIGHT_TO_KG):
        factor = WEIGHT_TO_KG.get(u or "kg", 1.0)
        return round(num * factor, 4), "kg"

    return num, u


def convert_currency_to_usd(raw_val: str, currency: str | None, fx_map: dict[str, float]) -> tuple[float | None, str]:
    num = parse_float(raw_val)
    if num is None:
        return None, currency or "USD"
    cur = (currency or "").strip().upper()
    if not cur:
        m = re.search(r"\b(USD|EUR|AED|CNY|IRR)\b", raw_val.upper())
        cur = m.group(1) if m else "USD"
    rate = fx_map.get(cur, 1.0)
    return round(num * rate, 4), cur


def normalize_entity_text(val: str) -> str:
    s = normalize_digits(val).lower()
    s = re.sub(r"\b(co\.?|ltd\.?|llc|inc\.?|p\.?j\.?s\.?c\.?|corp\.?|company|trading|petrochemical|port\s+of)\b", " ", s)
    s = re.sub(r"[^a-z0-9\u0600-\u06FF]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _find_consensus_and_outlier(converted_by_doc: dict[str, Any], tolerance: float = 0.005) -> tuple[str | None, str | None]:
    """Finds majority consensus value and single outlier doc_type if one document diverges from >=2 agreeing docs."""
    docs = list(converted_by_doc.keys())
    if len(docs) < 2:
        return None, None

    # Group docs whose values agree
    clusters: list[list[str]] = []
    for dt in docs:
        val = converted_by_doc[dt]
        placed = False
        for cluster in clusters:
            ref_val = converted_by_doc[cluster[0]]
            if isinstance(val, (int, float)) and isinstance(ref_val, (int, float)):
                denom = max(abs(float(ref_val)), 1e-9)
                if abs(float(val) - float(ref_val)) / denom <= tolerance:
                    cluster.append(dt)
                    placed = True
                    break
            elif str(val) == str(ref_val):
                cluster.append(dt)
                placed = True
                break
        if not placed:
            clusters.append([dt])

    clusters.sort(key=len, reverse=True)
    if len(clusters) >= 2 and len(clusters[0]) > len(clusters[-1]):
        outlier_doc = clusters[-1][0]
        consensus_doc = clusters[0][0]
        return str(converted_by_doc[consensus_doc]), outlier_doc

    # If only 2 docs exist (e.g. Invoice vs Packing List),Invoice/Contract acts as commercial master reference
    priority = ["contract", "invoice", "bill_of_lading", "permit", "packing_list"]
    ordered = sorted(docs, key=lambda d: priority.index(d) if d in priority else 99)
    return str(converted_by_doc[ordered[0]]), ordered[-1]


def evaluate_consistency(
    snapshots: list[FieldSnapshot],
    present_doc_types: set[str],
    rules: list[dict[str, Any]],
) -> tuple[list[DetectedDiscrepancy], list[dict[str, Any]]]:
    """Runs all active dynamic rules and builds both DetectedDiscrepancies and the Cross-Document Comparison Matrix."""
    # Map (doc_type, field_key) -> FieldSnapshot
    by_doc_field: dict[tuple[str, str], FieldSnapshot] = {}
    doc_currencies: dict[str, str] = {}
    for snap in snapshots:
        if snap.field_key == "currency" and snap.value:
            doc_currencies[snap.doc_type] = snap.value.strip().upper()[:3]
    for snap in snapshots:
        snap.currency_hint = doc_currencies.get(snap.doc_type) or snap.unit
        by_doc_field[(snap.doc_type, snap.field_key)] = snap

    discrepancies: list[DetectedDiscrepancy] = []
    field_mismatch_map: dict[str, DetectedDiscrepancy] = {}

    for rule in rules:
        if not rule.get("is_active", True):
            continue

        code = rule["code"]
        comp_type = rule["comparison_type"]
        tol = float(rule.get("tolerance") or 0.0)
        severity = rule.get("severity", "major")
        weight = int(rule.get("risk_weight") or 10)
        target_docs: list[str] = rule.get("target_doc_types") or []
        target_fields: list[str] = rule.get("target_fields") or []
        cfg = rule.get("config_json") or {}

        if comp_type == "completeness":
            req_docs = cfg.get("required_docs") or target_docs
            missing = [d for d in req_docs if d not in present_doc_types]
            if missing and len(present_doc_types) > 0:
                missing_fa = "، ".join(DOC_TYPE_LABELS.get(d, (d, d))[0] for d in missing)
                missing_en = ", ".join(DOC_TYPE_LABELS.get(d, (d, d))[1] for d in missing)
                discrepancies.append(
                    DetectedDiscrepancy(
                        rule_code=code,
                        field_key="mandatory_documents",
                        title_fa="نقص اسناد پایه الزامی در پرونده",
                        title_en="Missing Mandatory Core Trade Documents",
                        description_fa=f"اسناد الزامی زیر هنوز بارگذاری نشده‌اند: {missing_fa}.",
                        description_en=f"The following mandatory trade documents are missing: {missing_en}.",
                        severity=severity,
                        documents_involved=missing,
                        values_by_doc={d: "MISSING" for d in missing},
                        diff_percent=None,
                        outlier_doc_type=missing[0],
                        consensus_value="REQUIRED",
                        risk_points=weight,
                    )
                )
            continue

        for field_key in target_fields:
            label_fa, label_en = FIELD_DEFINITIONS.get(field_key, (field_key, field_key))
            doc_snaps = {
                dt: by_doc_field[(dt, field_key)]
                for dt in target_docs
                if (dt, field_key) in by_doc_field and str(by_doc_field[(dt, field_key)].value).strip() != ""
            }
            if len(doc_snaps) < 2:
                continue

            if comp_type == "numeric_tolerance":
                converted: dict[str, float] = {}
                display_vals: dict[str, str] = {}
                base_unit = "kg"
                for dt, sn in doc_snaps.items():
                    num_val, u = convert_to_base_numeric(field_key, sn.value, sn.unit)
                    if num_val is not None:
                        converted[dt] = num_val
                        base_unit = u or base_unit
                        display_vals[dt] = f"{sn.value}" + (f" {sn.unit}" if sn.unit and sn.unit.lower() not in sn.value.lower() else "")
                if len(converted) >= 2:
                    min_v = min(converted.values())
                    max_v = max(converted.values())
                    ref = max(min_v, 1e-9)
                    diff_ratio = (max_v - min_v) / ref
                    if diff_ratio > tol + 1e-9:
                        consensus_val, outlier_doc = _find_consensus_and_outlier(converted, tol)
                        pct = round(diff_ratio * 100.0, 2)
                        en_title = (
                            "Weight Inconsistency detected"
                            if "weight" in field_key
                            else f"{label_en} Inconsistency detected"
                        )
                        fa_title = f"مغایرت {label_fa} بین اسناد تشخیص داده شد"
                        vals_summary_fa = " | ".join(
                            f"{DOC_TYPE_LABELS.get(d, (d, d))[0]}: {display_vals[d]}" for d in converted
                        )
                        vals_summary_en = " | ".join(
                            f"{DOC_TYPE_LABELS.get(d, (d, d))[1]}: {display_vals[d]}" for d in converted
                        )
                        disc = DetectedDiscrepancy(
                            rule_code=code,
                            field_key=field_key,
                            title_fa=fa_title,
                            title_en=en_title,
                            description_fa=(
                                f"اختلاف {pct}% در «{label_fa}» فراتر از تلرانس مجاز ({round(tol * 100, 2)}%) است: {vals_summary_fa}."
                            ),
                            description_en=(
                                f"{en_title}: {pct}% variance exceeds {round(tol * 100, 2)}% tolerance ({vals_summary_en})."
                            ),
                            severity=severity,
                            documents_involved=list(converted.keys()),
                            values_by_doc=display_vals,
                            diff_percent=pct,
                            outlier_doc_type=outlier_doc,
                            consensus_value=f"{consensus_val} {base_unit}".strip() if consensus_val else None,
                            risk_points=weight,
                        )
                        discrepancies.append(disc)
                        field_mismatch_map[field_key] = disc

            elif comp_type == "currency_tolerance":
                fx_map = cfg.get("fx_to_usd") or DEFAULT_FX_TO_USD
                converted_usd: dict[str, float] = {}
                display_vals = {}
                for dt, sn in doc_snaps.items():
                    usd_val, cur = convert_currency_to_usd(sn.value, sn.currency_hint, fx_map)
                    if usd_val is not None:
                        converted_usd[dt] = usd_val
                        display_vals[dt] = f"{sn.value} ({cur})" if cur not in sn.value.upper() else sn.value
                if len(converted_usd) >= 2:
                    min_v = min(converted_usd.values())
                    max_v = max(converted_usd.values())
                    diff_ratio = (max_v - min_v) / max(min_v, 1e-9)
                    if diff_ratio > tol + 1e-9:
                        consensus_val, outlier_doc = _find_consensus_and_outlier(converted_usd, tol)
                        pct = round(diff_ratio * 100.0, 2)
                        disc = DetectedDiscrepancy(
                            rule_code=code,
                            field_key=field_key,
                            title_fa=f"مغایرت {label_fa} بین اسناد مالی و قراردادی",
                            title_en=f"{label_en} Discrepancy Detected",
                            description_fa=f"اختلاف {pct}% در ارزش معادل دلاری اسناد مشاهده شد ({' | '.join(f'{d}: {v}' for d, v in display_vals.items())}).",
                            description_en=f"{pct}% variance in FX-normalized value across documents ({' | '.join(f'{d}: {v}' for d, v in display_vals.items())}).",
                            severity=severity,
                            documents_involved=list(converted_usd.keys()),
                            values_by_doc=display_vals,
                            diff_percent=pct,
                            outlier_doc_type=outlier_doc,
                            consensus_value=consensus_val,
                            risk_points=weight,
                        )
                        discrepancies.append(disc)
                        field_mismatch_map[field_key] = disc

            elif comp_type == "exact_normalized":
                norm_map: dict[str, str] = {}
                display_vals = {}
                digits_len = int(cfg.get("compare_digits") or 0)
                for dt, sn in doc_snaps.items():
                    display_vals[dt] = sn.value
                    if field_key == "hs_code":
                        digits = re.sub(r"[^0-9]", "", normalize_digits(sn.value))
                        norm_map[dt] = digits[:digits_len] if digits_len and len(digits) >= digits_len else digits
                    elif field_key == "incoterms":
                        m = re.search(r"\b(FOB|CIF|CFR|DAP|DDP|EXW|FCA|CPT|CIP)\b", sn.value.upper())
                        norm_map[dt] = m.group(1) if m else sn.value.strip().upper()
                    else:
                        norm_map[dt] = normalize_digits(sn.value).strip().upper()

                if len(set(norm_map.values())) > 1:
                    consensus_val, outlier_doc = _find_consensus_and_outlier(norm_map, 0.0)
                    disc = DetectedDiscrepancy(
                        rule_code=code,
                        field_key=field_key,
                        title_fa=f"عدم تطابق {label_fa} بین اسناد",
                        title_en=f"{label_en} Mismatch Detected",
                        description_fa=f"مقادیر «{label_fa}» در اسناد یکسان نیستند: {' | '.join(f'{DOC_TYPE_LABELS.get(d, (d, d))[0]}: {v}' for d, v in display_vals.items())}.",
                        description_en=f"{label_en} values diverge across documents: {' | '.join(f'{DOC_TYPE_LABELS.get(d, (d, d))[1]}: {v}' for d, v in display_vals.items())}.",
                        severity=severity,
                        documents_involved=list(norm_map.keys()),
                        values_by_doc=display_vals,
                        diff_percent=None,
                        outlier_doc_type=outlier_doc,
                        consensus_value=consensus_val,
                        risk_points=weight,
                    )
                    discrepancies.append(disc)
                    field_mismatch_map[field_key] = disc

            elif comp_type == "fuzzy_entity":
                norm_entities = {dt: normalize_entity_text(sn.value) for dt, sn in doc_snaps.items()}
                display_vals = {dt: sn.value for dt, sn in doc_snaps.items()}
                dts = list(norm_entities.keys())
                min_sim = 1.0
                for i in range(len(dts)):
                    for j in range(i + 1, len(dts)):
                        a, b = norm_entities[dts[i]], norm_entities[dts[j]]
                        sim = 1.0 if (a in b or b in a) and min(len(a), len(b)) >= 4 else SequenceMatcher(None, a, b).ratio()
                        min_sim = min(min_sim, sim)
                if (1.0 - min_sim) > tol:
                    consensus_val, outlier_doc = _find_consensus_and_outlier(norm_entities, 0.0)
                    disc = DetectedDiscrepancy(
                        rule_code=code,
                        field_key=field_key,
                        title_fa=f"مغایرت نام/مشخصات در «{label_fa}»",
                        title_en=f"{label_en} Entity Discrepancy",
                        description_fa=f"تفاوت معنادار در «{label_fa}» بین اسناد: {' | '.join(f'{DOC_TYPE_LABELS.get(d, (d, d))[0]}: {v}' for d, v in display_vals.items())}.",
                        description_en=f"Significant divergence in {label_en}: {' | '.join(f'{DOC_TYPE_LABELS.get(d, (d, d))[1]}: {v}' for d, v in display_vals.items())}.",
                        severity=severity,
                        documents_involved=dts,
                        values_by_doc=display_vals,
                        diff_percent=round((1.0 - min_sim) * 100.0, 1),
                        outlier_doc_type=outlier_doc,
                        consensus_value=display_vals.get(dts[0]),
                        risk_points=weight,
                    )
                    discrepancies.append(disc)
                    field_mismatch_map[field_key] = disc

    # Build Cross-Document Comparison Matrix rows
    comparison_fields = [
        "commodity_name",
        "hs_code",
        "quantity",
        "gross_weight",
        "net_weight",
        "total_value",
        "currency",
        "incoterms",
        "seller",
        "buyer",
        "port_of_loading",
        "port_of_discharge",
    ]
    ordered_doc_types = [d for d in ["invoice", "packing_list", "bill_of_lading", "contract", "permit"] if d in present_doc_types]
    if not ordered_doc_types:
        ordered_doc_types = ["invoice", "packing_list", "bill_of_lading"]

    matrix_rows: list[dict[str, Any]] = []
    for fk in comparison_fields:
        label_fa, label_en = FIELD_DEFINITIONS[fk]
        cells: dict[str, dict[str, Any] | None] = {}
        populated_count = 0
        disc_for_field = field_mismatch_map.get(fk)

        for dt in ordered_doc_types:
            sn = by_doc_field.get((dt, fk))
            if sn and str(sn.value).strip():
                populated_count += 1
                is_outlier = bool(disc_for_field and disc_for_field.outlier_doc_type == dt)
                cells[dt] = {
                    "value": sn.value,
                    "unit": sn.unit,
                    "confidence": sn.confidence,
                    "manually_verified": sn.manually_verified,
                    "cell_status": "mismatch" if (disc_for_field and (is_outlier or disc_for_field.outlier_doc_type is None)) else "matched",
                }
            else:
                cells[dt] = None

        if populated_count == 0:
            continue

        if disc_for_field:
            row_status = "mismatch"
        elif populated_count >= 2:
            row_status = "matched"
        else:
            row_status = "single_source"

        matrix_rows.append({
            "field_key": fk,
            "label_fa": label_fa,
            "label_en": label_en,
            "status": row_status,
            "severity": disc_for_field.severity if disc_for_field else None,
            "diff_percent": disc_for_field.diff_percent if disc_for_field else 0.0,
            "cells": cells,
            "discrepancy_title_fa": disc_for_field.title_fa if disc_for_field else None,
            "discrepancy_title_en": disc_for_field.title_en if disc_for_field else None,
        })

    return discrepancies, matrix_rows
