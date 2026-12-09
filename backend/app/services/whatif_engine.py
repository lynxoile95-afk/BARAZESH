from __future__ import annotations

from copy import deepcopy
import json
import re
from typing import Any

import httpx

from ..config import settings
from ..security import normalize_digits
from .consistency_engine import FieldSnapshot, evaluate_consistency
from .extraction_engine import normalize_field_value
from .risk_engine import calculate_risk_score
from .root_cause_engine import analyze_root_causes_and_actions


DOC_KEYWORDS: list[tuple[str, list[str]]] = [
    ("packing_list", ["packing list", "packing", "پکینگ", "عدل‌بندی", "عدل بندی"]),
    ("invoice", ["invoice", "فاکتور", "اینویس", "پیش‌فاکتور"]),
    ("bill_of_lading", ["bill of lading", "b/l", "bl", "بارنامه"]),
    ("permit", ["permit", "customs", "declaration", "مجوز", "اظهارنامه"]),
    ("contract", ["contract", "قرارداد"]),
]

FIELD_KEYWORDS: list[tuple[str, list[str]]] = [
    ("gross_weight", ["gross weight", "weight", "وزن ناخالص", "وزن"]),
    ("net_weight", ["net weight", "وزن خالص"]),
    ("hs_code", ["hs code", "hs", "tariff", "کد تعرفه", "تعرفه", "کد کالا"]),
    ("total_value", ["total value", "value", "amount", "price", "ارزش", "مبلغ", "قیمت"]),
    ("quantity", ["quantity", "qty", "مقدار", "تعداد"]),
    ("incoterms", ["incoterms", "اینکوترمز", "شرایط تحویل", "شرایط حمل"]),
    ("port_of_loading", ["port of loading", "loading port", "بندر مبدأ", "بندر مبدا"]),
    ("port_of_discharge", ["port of discharge", "destination", "بندر مقصد"]),
]


def interpret_natural_language_whatif(
    query_text: str,
    current_snapshots: list[FieldSnapshot],
    current_discrepancies: list[dict[str, Any]],
) -> list[dict[str, str]]:
    """Interprets Persian or English natural-language What-If queries into concrete field overrides.
    Uses Anthropic Claude if configured, with a high-precision bilingual domain intent parser fallback.
    """
    q = normalize_digits(query_text or "").strip()
    if not q:
        return []

    if settings.anthropic_api_key:
        try:
            state_desc = [
                {"doc": s.doc_type, "field": s.field_key, "value": s.value, "unit": s.unit}
                for s in current_snapshots
            ]
            prompt = (
                "Convert the user's trade What-If question into a JSON array of overrides: "
                "[{\"document_type\": ..., \"field_key\": ..., \"new_value\": ...}].\n"
                f"Current fields: {json.dumps(state_desc, ensure_ascii=False)}\n"
                f"User question: {q}"
            )
            with httpx.Client(timeout=12.0) as client:
                resp = client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": settings.anthropic_api_key,
                        "anthropic-version": "2023-06-01",
                        "content-type": "application/json",
                    },
                    json={
                        "model": settings.anthropic_model,
                        "max_tokens": 512,
                        "messages": [{"role": "user", "content": prompt}],
                    },
                )
                resp.raise_for_status()
                txt = resp.json()["content"][0]["text"]
                m = re.search(r"\[[\s\S]*\]", txt)
                if m:
                    arr = json.loads(m.group(0))
                    if isinstance(arr, list) and arr:
                        return arr
        except Exception:
            pass

    q_lower = q.lower()
    inferred_overrides: list[dict[str, str]] = []

    # Check if user asks "what if all discrepancies / everything is fixed?"
    fix_all = any(kw in q_lower for kw in ["همه مغایرت", "تمام مغایرت", "all discrepanc", "fix all", "همه موارد"])

    matched_fields: list[str] = []
    for fk, kws in FIELD_KEYWORDS:
        if any(kw in q_lower for kw in kws):
            matched_fields.append(fk)

    matched_doc: str | None = None
    for dt, kws in DOC_KEYWORDS:
        if any(kw in q_lower for kw in kws):
            matched_doc = dt
            break

    # Check if user supplied an explicit number in the query (e.g., "25000")
    explicit_num_match = re.search(r"\b(\d[\d,]*(?:\.\d+)?)\b", q)
    explicit_num = explicit_num_match.group(1).replace(",", "") if explicit_num_match else None

    for disc in current_discrepancies:
        fk = disc.get("field_key")
        if fk == "mandatory_documents":
            continue
        if not fix_all and matched_fields and fk not in matched_fields:
            continue
        if not fix_all and not matched_fields and matched_doc and disc.get("root_document_type") != matched_doc:
            continue

        target_doc = matched_doc or disc.get("root_document_type")
        if not target_doc and disc.get("documents_involved"):
            target_doc = disc["documents_involved"][-1]

        # Find consensus / reference value from Invoice or consensus_value
        consensus_raw = disc.get("consensus_value") or ""
        new_val = explicit_num if (explicit_num and len(matched_fields) <= 1) else None
        if not new_val:
            # Prefer Invoice or Contract value for this field if available
            ref_snap = next(
                (s for s in current_snapshots if s.field_key == fk and s.doc_type in ("invoice", "contract") and s.doc_type != target_doc),
                None,
            )
            if ref_snap:
                new_val = ref_snap.value
            elif consensus_raw:
                new_val = consensus_raw

        if target_doc and fk and new_val:
            inferred_overrides.append({
                "document_type": target_doc,
                "field_key": fk,
                "new_value": str(new_val),
            })

    return inferred_overrides


def run_whatif_simulation(
    current_snapshots: list[FieldSnapshot],
    present_doc_types: set[str],
    rules: list[dict[str, Any]],
    approaching_deadlines: list[dict[str, Any]],
    unverified_low_conf_count: int,
    current_risk: dict[str, Any],
    current_discrepancies: list[dict[str, Any]],
    explicit_overrides: list[dict[str, Any]],
    query_text: str | None = None,
    thresholds: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Executes non-destructive What-If simulation and returns comparison against current state."""
    applied_overrides: list[dict[str, Any]] = list(explicit_overrides)
    if query_text and not applied_overrides:
        applied_overrides = interpret_natural_language_whatif(
            query_text, current_snapshots, current_discrepancies
        )

    sim_snapshots = deepcopy(current_snapshots)
    sim_doc_types = set(present_doc_types)

    # Check if user simulated uploading a missing document
    if query_text:
        ql = query_text.lower()
        for dt, kws in DOC_KEYWORDS:
            if any(kw in ql for kw in kws) and any(w in ql for w in ["آپلود", "اضافه", "بارگذاری", "upload", "add"]):
                sim_doc_types.add(dt)

    for ov in applied_overrides:
        dt = ov["document_type"]
        fk = ov["field_key"]
        new_v = str(ov["new_value"])
        unit_v = ov.get("unit")
        norm_v, inferred_unit = normalize_field_value(fk, new_v, unit_v)

        updated = False
        for sn in sim_snapshots:
            if sn.doc_type == dt and sn.field_key == fk:
                sn.value = new_v
                sn.normalized_value = norm_v
                if inferred_unit:
                    sn.unit = inferred_unit
                sn.manually_verified = True
                sn.confidence = 1.0
                updated = True
                break
        if not updated:
            sim_doc_types.add(dt)
            sim_snapshots.append(
                FieldSnapshot(
                    doc_type=dt,
                    field_key=fk,
                    value=new_v,
                    normalized_value=norm_v,
                    unit=inferred_unit,
                    confidence=1.0,
                    manually_verified=True,
                )
            )

    sim_detected, _ = evaluate_consistency(sim_snapshots, sim_doc_types, rules)
    sim_enriched, _, sim_actions = analyze_root_causes_and_actions(sim_detected)

    sim_low_conf = sum(1 for s in sim_snapshots if s.confidence < 0.80 and not s.manually_verified)
    sim_risk = calculate_risk_score(
        sim_enriched,
        approaching_deadlines,
        sim_low_conf,
        thresholds=thresholds,
    )

    prev_codes = {d["rule_code"] + "::" + d["field_key"]: d for d in current_discrepancies}
    new_codes = {d["rule_code"] + "::" + d["field_key"]: d for d in sim_enriched}

    resolved_items = [d for k, d in prev_codes.items() if k not in new_codes]
    remaining_items = list(sim_enriched)

    prev_score = int(current_risk["total_score"])
    new_score = int(sim_risk["total_score"])
    delta = prev_score - new_score

    # Generate alternative suggested scenarios for quick exploration
    alternative_scenarios: list[dict[str, Any]] = []
    if remaining_items:
        top_rem = remaining_items[0]
        alternative_scenarios.append({
            "title_fa": f"سناریوی تکمیلی: رفع «{top_rem['title_fa']}»",
            "title_en": f"Next Scenario: Resolve '{top_rem['title_en']}'",
            "estimated_further_reduction": top_rem["risk_points"],
            "Projected_score": max(0, new_score - int(top_rem["risk_points"])),
        })

    summary_fa = (
        f"با اعمال این سناریو، امتیاز ریسک پرونده از {prev_score} به {new_score} تغییر می‌کند "
        f"({delta} واحد کاهش) و {len(resolved_items)} مغایرت برطرف می‌شود."
        if delta > 0
        else f"در این سناریو امتیاز ریسک از {prev_score} به {new_score} تغییر می‌کند و {len(remaining_items)} مغایرت باقی می‌ماند."
    )
    summary_en = (
        f"Under this scenario, Case Risk Score drops from {prev_score} to {new_score} "
        f"(-{delta} pts), resolving {len(resolved_items)} discrepancy item(s)."
        if delta > 0
        else f"Under this scenario, Case Risk Score moves from {prev_score} to {new_score} with {len(remaining_items)} remaining discrepancy item(s)."
    )

    return {
        "previous_score": prev_score,
        "previous_level": current_risk["level"],
        "simulated_score": new_score,
        "simulated_level": sim_risk["level"],
        "score_delta": delta,
        "resolved_count": len(resolved_items),
        "remaining_count": len(remaining_items),
        "resolved_discrepancies": resolved_items,
        "remaining_discrepancies": remaining_items,
        "suggested_actions": sim_actions,
        "alternative_scenarios": alternative_scenarios,
        "interpreted_overrides": applied_overrides,
        "summary_fa": summary_fa,
        "summary_en": summary_en,
    }
