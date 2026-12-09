from __future__ import annotations

from app.services.consistency_engine import (
    DEFAULT_RULES,
    FieldSnapshot,
    convert_to_base_numeric,
    evaluate_consistency,
)
from app.services.risk_engine import calculate_risk_score
from app.services.root_cause_engine import analyze_root_causes_and_actions
from app.services.whatif_engine import run_whatif_simulation


def test_unit_conversion_mt_to_kg_matches_within_tolerance():
    kg_val, u1 = convert_to_base_numeric("gross_weight", "25 MT", "MT")
    assert kg_val == 25000.0
    assert u1 == "kg"

    snapshots = [
        FieldSnapshot("invoice", "gross_weight", "25,000 kg", "25000", "kg", 0.96, False),
        FieldSnapshot("contract", "gross_weight", "25 MT", "25", "mt", 0.95, False),
        FieldSnapshot("packing_list", "gross_weight", "25,100 kg", "25100", "kg", 0.94, False),  # 0.4% <= 0.5%
        FieldSnapshot("bill_of_lading", "gross_weight", "25,000 kg", "25000", "kg", 0.95, False),
    ]
    discs, matrix = evaluate_consistency(
        snapshots, {"invoice", "contract", "packing_list", "bill_of_lading"}, DEFAULT_RULES
    )
    weight_discs = [d for d in discs if d.field_key == "gross_weight"]
    assert len(weight_discs) == 0
    gw_row = next(r for r in matrix if r["field_key"] == "gross_weight")
    assert gw_row["status"] == "matched"


def test_weight_inconsistency_25000_vs_25500_and_root_cause():
    snapshots = [
        FieldSnapshot("invoice", "gross_weight", "25,000 kg", "25000", "kg", 0.96, False),
        FieldSnapshot("packing_list", "gross_weight", "25,500 kg", "25500", "kg", 0.95, False),
        FieldSnapshot("bill_of_lading", "gross_weight", "25,000 kg", "25000", "kg", 0.95, False),
    ]
    discs, _ = evaluate_consistency(
        snapshots, {"invoice", "packing_list", "bill_of_lading"}, DEFAULT_RULES
    )
    assert len(discs) == 1
    assert discs[0].title_en == "Weight Inconsistency detected"
    assert discs[0].diff_percent == 2.0
    assert discs[0].outlier_doc_type == "packing_list"

    enriched, impact_net, actions = analyze_root_causes_and_actions(discs)
    assert enriched[0]["root_document_type"] == "packing_list"
    assert "Packing List" in enriched[0]["root_cause_en"]
    assert actions[0]["risk_reduction"] == 20
    assert impact_net[0]["root_document_type"] == "packing_list"


def test_risk_score_bands_and_cap_100():
    fake_discs = [
        {
            "rule_code": "GROSS_WEIGHT_CONSISTENCY",
            "field_key": "gross_weight",
            "title_fa": "مغایرت وزن",
            "title_en": "Weight Inconsistency detected",
            "description_fa": "شرح",
            "description_en": "Desc",
            "severity": "critical",
            "risk_points": 45,
        },
        {
            "rule_code": "HS_CODE_CONSISTENCY",
            "field_key": "hs_code",
            "title_fa": "مغایرت کد تعرفه",
            "title_en": "HS Code Mismatch",
            "description_fa": "شرح",
            "description_en": "Desc",
            "severity": "critical",
            "risk_points": 50,
        },
    ]
    deadlines = [{"stage_key": "shipment", "title_fa": "حمل", "title_en": "Shipment", "days_remaining": 2}]
    risk = calculate_risk_score(fake_discs, deadlines, unverified_low_confidence_count=2)
    assert risk["total_score"] == 100
    assert risk["level"] == "high"
    assert "نقطه پرریسک" in risk["clearance_warning_fa"]


def test_whatif_natural_language_persian_query_non_destructive():
    snapshots = [
        FieldSnapshot("invoice", "gross_weight", "25,000 kg", "25000", "kg", 0.96, False),
        FieldSnapshot("packing_list", "gross_weight", "25,500 kg", "25500", "kg", 0.95, False),
        FieldSnapshot("bill_of_lading", "gross_weight", "25,000 kg", "25000", "kg", 0.95, False),
    ]
    present = {"invoice", "packing_list", "bill_of_lading"}
    detected, _ = evaluate_consistency(snapshots, present, DEFAULT_RULES)
    enriched, _, _ = analyze_root_causes_and_actions(detected)
    curr_risk = calculate_risk_score(enriched, [], 0)
    assert curr_risk["total_score"] == 20

    sim = run_whatif_simulation(
        current_snapshots=snapshots,
        present_doc_types=present,
        rules=DEFAULT_RULES,
        approaching_deadlines=[],
        unverified_low_conf_count=0,
        current_risk=curr_risk,
        current_discrepancies=enriched,
        explicit_overrides=[],
        query_text="اگر وزن Packing List اصلاح شود چه می‌شود؟",
    )
    assert sim["simulated_score"] == 0
    assert sim["resolved_count"] == 1
    # Verify original snapshot was not mutated
    pl_snap = next(s for s in snapshots if s.doc_type == "packing_list")
    assert pl_snap.value == "25,500 kg"
