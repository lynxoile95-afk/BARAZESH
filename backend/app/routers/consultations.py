from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_roles
from ..models import AuditLog, ConsultationRequest, Notification, Organization, User
from ..schemas import ConsultationCreateRequest, ConsultationRespondRequest


router = APIRouter(tags=["Consultations"])


def _serialize_consultation(db: Session, cr: ConsultationRequest) -> dict[str, Any]:
    req_user = db.query(User).filter(User.id == cr.user_id).first()
    org = db.query(Organization).filter(Organization.id == cr.organization_id).first() if cr.organization_id else None
    adv = db.query(User).filter(User.id == cr.advisor_id).first() if cr.advisor_id else None
    return {
        "id": cr.id,
        "user_id": cr.user_id,
        "requester_name": f"{req_user.first_name} {req_user.last_name}" if req_user else "—",
        "requester_email": req_user.email if req_user else "—",
        "organization_name": org.name if org else None,
        "sector": cr.sector,
        "topic": cr.topic,
        "details": cr.details,
        "status": cr.status,
        "advisor_name": f"{adv.first_name} {adv.last_name}" if adv else None,
        "advisor_response": cr.advisor_response,
        "responded_at": cr.responded_at.isoformat() if cr.responded_at else None,
        "created_at": cr.created_at.isoformat(),
    }


@router.get("/consultations")
def list_consultations(
    status_filter: str | None = Query(default=None, alias="status"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    q = db.query(ConsultationRequest)
    if user.role not in ("advisor", "admin"):
        q = q.filter(ConsultationRequest.user_id == user.id)
    if status_filter:
        q = q.filter(ConsultationRequest.status == status_filter)
    items = q.order_by(ConsultationRequest.id.desc()).all()
    return [_serialize_consultation(db, item) for item in items]


@router.post("/consultations", status_code=status.HTTP_201_CREATED)
def create_consultation(
    payload: ConsultationCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if len((payload.topic or "").strip()) < 3:
        raise HTTPException(
            status_code=400,
            detail={
                "message_fa": "موضوع مشاوره باید حداقل ۳ نویسه باشد.",
                "message_en": "Consultation topic must be at least 3 characters.",
            },
        )
    cr = ConsultationRequest(
        user_id=user.id,
        organization_id=user.organization_id,
        sector=payload.sector or user.activity_sector,
        topic=payload.topic.strip(),
        details=(payload.details or "").strip() or None,
        status="new",
    )
    db.add(cr)
    db.flush()

    advisors = db.query(User).filter(User.role.in_(["advisor", "admin"])).all()
    for adv in advisors:
        db.add(
            Notification(
                user_id=adv.id,
                channel="in_app",
                category="new_consultation",
                title_fa=f"درخواست مشاوره جدید: {cr.topic}",
                title_en=f"New Consultation Request: {cr.topic}",
                body_fa=f"کاربر: {user.first_name} {user.last_name} | حوزه: {cr.sector}",
                body_en=f"From: {user.first_name} {user.last_name} | Sector: {cr.sector}",
                link_url="/consultations",
            )
        )

    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_email=user.email,
            entity_type="ConsultationRequest",
            entity_id=cr.id,
            action="CONSULTATION_CREATED",
            new_value=cr.topic,
        )
    )
    db.commit()
    db.refresh(cr)
    return _serialize_consultation(db, cr)


@router.post("/consultations/{consultation_id}/respond")
def respond_to_consultation(
    consultation_id: int,
    payload: ConsultationRespondRequest,
    advisor: User = Depends(require_roles("advisor", "admin")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    cr = db.query(ConsultationRequest).filter(ConsultationRequest.id == consultation_id).first()
    if not cr:
        raise HTTPException(
            status_code=404,
            detail={"message_fa": "درخواست مشاوره یافت نشد.", "message_en": "Consultation request not found."},
        )
    if payload.status not in ("in_review", "answered"):
        raise HTTPException(status_code=400, detail={"message_fa": "وضعیت نامعتبر است.", "message_en": "Invalid status."})

    cr.status = payload.status
    cr.advisor_id = advisor.id
    cr.advisor_response = payload.advisor_response.strip()
    if payload.status == "answered":
        cr.responded_at = datetime.now(timezone.utc)

    # Notify requesting user in-app and via email notification log
    db.add(
        Notification(
            user_id=cr.user_id,
            channel="email",
            category="consultation_answered",
            title_fa=f"پاسخ مشاور ZAGROUS به درخواست «{cr.topic}» ثبت شد",
            title_en=f"ZAGROUS Advisor Responded to '{cr.topic}'",
            body_fa=cr.advisor_response[:400],
            body_en=cr.advisor_response[:400],
            link_url="/account",
        )
    )
    db.add(
        AuditLog(
            actor_user_id=advisor.id,
            actor_email=advisor.email,
            entity_type="ConsultationRequest",
            entity_id=cr.id,
            action="CONSULTATION_RESPONDED",
            new_value=payload.status,
        )
    )
    db.commit()
    db.refresh(cr)
    return _serialize_consultation(db, cr)
