from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_roles
from ..models import AuditLog, Notification, Organization, RuleDefinition, Subscription, TradeCase, User
from ..schemas import RuleUpdateItem, SubscriptionDecisionRequest
from ..services.case_orchestrator import recalculate_trade_case


router = APIRouter(tags=["Admin — Rules, Subscriptions & Audit"])


def _serialize_rule(r: RuleDefinition) -> dict[str, Any]:
    return {
        "id": r.id,
        "code": r.code,
        "name_fa": r.name_fa,
        "name_en": r.name_en,
        "description_fa": r.description_fa,
        "description_en": r.description_en,
        "target_fields": r.target_fields,
        "target_doc_types": r.target_doc_types,
        "comparison_type": r.comparison_type,
        "tolerance": r.tolerance,
        "severity": r.severity,
        "risk_weight": r.risk_weight,
        "is_active": r.is_active,
        "config_json": r.config_json or {},
    }


@router.get("/rules")
def list_rules(
    _admin: User = Depends(require_roles("admin", "specialist")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rules = db.query(RuleDefinition).order_by(RuleDefinition.id.asc()).all()
    return [_serialize_rule(r) for r in rules]


@router.put("/rules")
def update_rules_bulk(
    items: list[RuleUpdateItem],
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    for item in items:
        rule = db.query(RuleDefinition).filter(RuleDefinition.code == item.code).first()
        if rule:
            old_tol = rule.tolerance
            old_w = rule.risk_weight
            rule.name_fa = item.name_fa
            rule.name_en = item.name_en
            rule.description_fa = item.description_fa
            rule.description_en = item.description_en
            rule.target_fields = item.target_fields
            rule.target_doc_types = item.target_doc_types
            rule.comparison_type = item.comparison_type
            rule.tolerance = max(0.0, float(item.tolerance))
            rule.severity = item.severity
            rule.risk_weight = max(0, min(100, int(item.risk_weight)))
            rule.is_active = item.is_active
            if item.config_json is not None:
                rule.config_json = item.config_json
            db.add(
                AuditLog(
                    actor_user_id=admin.id,
                    actor_email=admin.email,
                    entity_type="RuleDefinition",
                    entity_id=rule.id,
                    action="RULE_UPDATED",
                    field_name=rule.code,
                    old_value=f"tol={old_tol}, weight={old_w}",
                    new_value=f"tol={rule.tolerance}, weight={rule.risk_weight}, active={rule.is_active}",
                )
            )
        else:
            new_r = RuleDefinition(
                code=item.code,
                name_fa=item.name_fa,
                name_en=item.name_en,
                description_fa=item.description_fa,
                description_en=item.description_en,
                target_fields=item.target_fields,
                target_doc_types=item.target_doc_types,
                comparison_type=item.comparison_type,
                tolerance=max(0.0, float(item.tolerance)),
                severity=item.severity,
                risk_weight=max(0, min(100, int(item.risk_weight))),
                is_active=item.is_active,
                config_json=item.config_json or {},
            )
            db.add(new_r)

    db.commit()
    # Recalculate open trade cases so rule/tolerance updates reflect immediately
    open_cases = db.query(TradeCase).filter(TradeCase.status != "closed").all()
    for tc in open_cases:
        recalculate_trade_case(db, tc)

    rules = db.query(RuleDefinition).order_by(RuleDefinition.id.asc()).all()
    return [_serialize_rule(r) for r in rules]


@router.get("/admin/subscriptions")
def list_subscriptions(
    status_filter: str | None = Query(default=None, alias="status"),
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    q = db.query(Subscription)
    if status_filter:
        q = q.filter(Subscription.status == status_filter)
    subs = q.order_by(Subscription.id.desc()).all()

    out: list[dict[str, Any]] = []
    for s in subs:
        u = db.query(User).filter(User.id == s.user_id).first()
        if not u:
            continue
        org = db.query(Organization).filter(Organization.id == u.organization_id).first() if u.organization_id else None
        out.append({
            "id": s.id,
            "user_id": u.id,
            "person_type": u.person_type,
            "full_name": f"{u.first_name} {u.last_name}",
            "email": u.email,
            "phone_masked": u.phone_masked,
            "national_id_masked": u.national_id_masked,
            "activity_sector": u.activity_sector,
            "organization_name": org.name if org else None,
            "role": u.role,
            "status": s.status,
            "admin_note": s.admin_note,
            "reviewed_at": s.reviewed_at.isoformat() if s.reviewed_at else None,
            "created_at": s.created_at.isoformat(),
        })
    return out


@router.post("/admin/subscriptions/{subscription_id}/approve")
def approve_subscription(
    subscription_id: int,
    payload: SubscriptionDecisionRequest | None = None,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    sub = db.query(Subscription).filter(Subscription.id == subscription_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail={"message_fa": "درخواست اشتراک یافت نشد.", "message_en": "Subscription not found."})

    old_st = sub.status
    sub.status = "approved"
    sub.reviewed_by_id = admin.id
    sub.reviewed_at = datetime.now(timezone.utc)
    if payload and payload.note:
        sub.admin_note = payload.note

    db.add(
        Notification(
            user_id=sub.user_id,
            channel="email",
            category="subscription_approved",
            title_fa="اشتراک شما در سامانه ZAGROUS تأیید و فعال شد",
            title_en="Your ZAGROUS Subscription Has Been Approved",
            body_fa="اکنون می‌توانید به ماژول «پرونده‌های بازرگانی هوشمند (Smart Trade Folder)» دسترسی داشته و پرونده جدید ثبت کنید.",
            body_en="You now have full access to Smart Trade Folder to create and verify trade cases.",
            link_url="/cases",
        )
    )
    db.add(
        AuditLog(
            actor_user_id=admin.id,
            actor_email=admin.email,
            entity_type="Subscription",
            entity_id=sub.id,
            action="SUBSCRIPTION_APPROVED",
            old_value=old_st,
            new_value="approved",
        )
    )
    db.commit()
    return {"id": sub.id, "status": sub.status, "reviewed_at": sub.reviewed_at.isoformat()}


@router.post("/admin/subscriptions/{subscription_id}/reject")
def reject_subscription(
    subscription_id: int,
    payload: SubscriptionDecisionRequest | None = None,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    sub = db.query(Subscription).filter(Subscription.id == subscription_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail={"message_fa": "درخواست اشتراک یافت نشد.", "message_en": "Subscription not found."})

    old_st = sub.status
    sub.status = "rejected"
    sub.reviewed_by_id = admin.id
    sub.reviewed_at = datetime.now(timezone.utc)
    if payload and payload.note:
        sub.admin_note = payload.note

    db.add(
        Notification(
            user_id=sub.user_id,
            channel="email",
            category="subscription_rejected",
            title_fa="نتیجه بررسی درخواست اشتراک ZAGROUS",
            title_en="ZAGROUS Subscription Review Update",
            body_fa=f"درخواست اشتراک شما نیاز به تکمیل اطلاعات دارد. توضیح مدیر: {sub.admin_note or 'لطفاً با پشتیبانی تماس بگیرید.'}",
            body_en=f"Your subscription request was declined. Note: {sub.admin_note or 'Please contact support.'}",
            link_url="/account",
        )
    )
    db.add(
        AuditLog(
            actor_user_id=admin.id,
            actor_email=admin.email,
            entity_type="Subscription",
            entity_id=sub.id,
            action="SUBSCRIPTION_REJECTED",
            old_value=old_st,
            new_value="rejected",
        )
    )
    db.commit()
    return {"id": sub.id, "status": sub.status, "reviewed_at": sub.reviewed_at.isoformat()}


@router.get("/admin/audit-logs")
def list_audit_logs(
    limit: int = Query(default=100, le=300),
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    logs = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(limit).all()
    return [
        {
            "id": l.id,
            "actor_user_id": l.actor_user_id,
            "actor_email": l.actor_email,
            "case_id": l.case_id,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "action": l.action,
            "field_name": l.field_name,
            "old_value": l.old_value,
            "new_value": l.new_value,
            "details_json": l.details_json,
            "ip_address": l.ip_address,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]
