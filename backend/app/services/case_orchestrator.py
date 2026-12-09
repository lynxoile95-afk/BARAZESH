from __future__ import annotations

from typing import Any, Callable
from sqlalchemy.orm import Session

from ..models import (
    ActionItem,
    Deadline,
    Discrepancy,
    Document,
    ExtractedField,
    Notification,
    RiskScore,
    RuleDefinition,
    TradeCase,
)
from .consistency_engine import FieldSnapshot, evaluate_consistency
from .deadline_engine import build_default_deadlines, refresh_deadline_metrics
from .risk_engine import calculate_risk_score
from .root_cause_engine import analyze_root_causes_and_actions


class IntegrationEventBus:
    """Extension hook for future out-of-scope modules (ERP, Accounting, Inventory, Multi-Company).
    Allows subscribing external listeners to domain events without modifying Smart Trade Folder core.
    """

    def __init__(self) -> None:
        self._subscribers: list[Callable[[str, dict[str, Any]], None]] = []

    def subscribe(self, handler: Callable[[str, dict[str, Any]], None]) -> None:
        self._subscribers.append(handler)

    def emit(self, event_name: str, payload: dict[str, Any]) -> None:
        for handler in self._subscribers:
            try:
                handler(event_name, payload)
            except Exception:
                pass


integration_event_bus = IntegrationEventBus()


def get_active_rules_dicts(db: Session) -> list[dict[str, Any]]:
    rules = db.query(RuleDefinition).order_by(RuleDefinition.id.asc()).all()
    return [
        {
            "id": r.id,
            "code": r.code,
            "name_fa": r.name_fa,
            "name_en": r.name_en,
            "target_fields": r.target_fields,
            "target_doc_types": r.target_doc_types,
            "comparison_type": r.comparison_type,
            "tolerance": r.tolerance,
            "severity": r.severity,
            "risk_weight": r.risk_weight,
            "is_active": r.is_active,
            "config_json": r.config_json or {},
        }
        for r in rules
    ]


def ensure_case_deadlines(db: Session, trade_case: TradeCase) -> list[Deadline]:
    existing = db.query(Deadline).filter(Deadline.case_id == trade_case.id).order_by(Deadline.stage_order).all()
    if not existing:
        for item in build_default_deadlines():
            dl = Deadline(case_id=trade_case.id, **item)
            db.add(dl)
            existing.append(dl)
        db.flush()

    for dl in existing:
        new_status, days_rem, alert_lvl = refresh_deadline_metrics(dl.due_date, dl.status)
        prev_alert = dl.alert_level
        dl.status = new_status
        dl.days_remaining = days_rem
        dl.alert_level = alert_lvl
        # Automated 7d / 3d / 1d / overdue notification dispatch
        if alert_lvl and alert_lvl != prev_alert and trade_case.owner_user_id:
            db.add(
                Notification(
                    user_id=trade_case.owner_user_id,
                    channel="in_app",
                    category="deadline_alert",
                    title_fa=f"هشدار مهلت پرونده {trade_case.reference_code}: {dl.title_fa}",
                    title_en=f"Deadline Alert ({trade_case.reference_code}): {dl.title_en}",
                    body_fa=(
                        f"مرحله «{dl.title_fa}» تنها {max(0, days_rem)} روز تا سررسید فاصله دارد. لطفاً اقدام لازم را انجام دهید."
                        if days_rem >= 0
                        else f"مهلت مرحله «{dl.title_fa}» به میزان {abs(days_rem)} روز گذشته است."
                    ),
                    body_en=(
                        f"Stage '{dl.title_en}' is due in {max(0, days_rem)} day(s)."
                        if days_rem >= 0
                        else f"Stage '{dl.title_en}' is overdue by {abs(days_rem)} day(s)."
                    ),
                    link_url=f"/cases/{trade_case.id}",
                )
            )
    db.flush()
    return existing


def recalculate_trade_case(db: Session, trade_case: TradeCase) -> dict[str, Any]:
    """Runs full Cross-Document Consistency, Root Cause, Action Priority, Timeline, and Risk Score
    pipeline for a TradeCase and persists the updated analysis.
    """
    docs = db.query(Document).filter(Document.case_id == trade_case.id).all()
    doc_type_by_id = {d.id: d.doc_type for d in docs}
    present_doc_types = {d.doc_type for d in docs}

    fields = db.query(ExtractedField).filter(ExtractedField.case_id == trade_case.id).all()
    snapshots: list[FieldSnapshot] = []
    unverified_low_conf = 0
    for f in fields:
        dt = doc_type_by_id.get(f.document_id, "invoice")
        if f.confidence < 0.80 and not f.manually_verified:
            unverified_low_conf += 1
        snapshots.append(
            FieldSnapshot(
                doc_type=dt,
                field_key=f.field_key,
                value=f.value,
                normalized_value=f.normalized_value,
                unit=f.unit,
                confidence=f.confidence,
                manually_verified=f.manually_verified,
            )
        )

    deadlines = ensure_case_deadlines(db, trade_case)
    approaching_dls = [
        {"stage_key": d.stage_key, "title_fa": d.title_fa, "title_en": d.title_en, "days_remaining": d.days_remaining}
        for d in deadlines
        if d.status in ("approaching", "has_issue") and d.days_remaining <= 7
    ]

    rules = get_active_rules_dicts(db)
    detected_discs, comparison_matrix = evaluate_consistency(snapshots, present_doc_types, rules)
    enriched_discs, impact_network, action_dicts = analyze_root_causes_and_actions(detected_discs)

    # Clear & persist Discrepancies
    db.query(Discrepancy).filter(Discrepancy.case_id == trade_case.id).delete()
    for d in enriched_discs:
        db.add(
            Discrepancy(
                case_id=trade_case.id,
                rule_code=d["rule_code"],
                field_key=d["field_key"],
                title_fa=d["title_fa"],
                title_en=d["title_en"],
                description_fa=d["description_fa"],
                description_en=d["description_en"],
                severity=d["severity"],
                documents_involved=d["documents_involved"],
                values_by_doc=d["values_by_doc"],
                diff_percent=d["diff_percent"],
                root_cause_fa=d["root_cause_fa"],
                root_cause_en=d["root_cause_en"],
                root_document_type=d["root_document_type"],
                impact_group=d["impact_group"],
                risk_points=d["risk_points"],
            )
        )

    # Clear & persist ActionItems
    db.query(ActionItem).filter(ActionItem.case_id == trade_case.id).delete()
    for act in action_dicts:
        db.add(
            ActionItem(
                case_id=trade_case.id,
                priority_rank=act["priority_rank"],
                title_fa=act["title_fa"],
                title_en=act["title_en"],
                description_fa=act["description_fa"],
                description_en=act["description_en"],
                target_field_key=act["target_field_key"],
                target_doc_type=act["target_doc_type"],
                suggested_value=act["suggested_value"],
                affected_documents=act["affected_documents"],
                resolves_discrepancy_count=act["resolves_discrepancy_count"],
                risk_reduction=act["risk_reduction"],
                is_completed=False,
            )
        )

    # Persist RiskScore snapshot
    risk_data = calculate_risk_score(
        enriched_discs if docs else [],
        approaching_dls if docs else [],
        unverified_low_conf if docs else 0,
    )
    risk_row = RiskScore(
        case_id=trade_case.id,
        total_score=risk_data["total_score"],
        level=risk_data["level"],
        breakdown=risk_data["breakdown"],
        explanation_fa=risk_data["explanation_fa"],
        explanation_en=risk_data["explanation_en"],
        clearance_warning_fa=risk_data["clearance_warning_fa"],
        clearance_warning_en=risk_data["clearance_warning_en"],
        high_risk_points_count=risk_data["high_risk_points_count"],
        thresholds_json=risk_data["thresholds_json"],
    )
    db.add(risk_row)

    # Update TradeCase lifecycle status (unless already closed)
    if trade_case.status != "closed":
        if not docs:
            trade_case.status = "draft"
        elif any(d["severity"] in ("critical", "major") for d in enriched_discs) or risk_data["total_score"] >= 40:
            trade_case.status = "has_issues"
        elif len(present_doc_types) >= 3 and risk_data["total_score"] < 40:
            trade_case.status = "ready_to_submit"
            integration_event_bus.emit("case.ready_to_submit", {"case_id": trade_case.id, "ref": trade_case.reference_code})
        else:
            trade_case.status = "under_review"

    db.commit()
    db.refresh(trade_case)
    return {
        "comparison_matrix": comparison_matrix,
        "impact_network": impact_network,
        "risk": risk_data,
    }
