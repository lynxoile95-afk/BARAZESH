from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


JSONType = JSON().with_variant(JSONB, "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    registration_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sector: Mapped[str] = mapped_column(String(64), default="petrochemical")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    users: Mapped[list["User"]] = relationship("User", back_populates="organization")
    cases: Mapped[list["TradeCase"]] = relationship("TradeCase", back_populates="organization")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    person_type: Mapped[str] = mapped_column(String(20), default="natural")  # natural | legal
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)

    # Encrypted at rest + masked representation + blind index for phone login
    national_id_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    national_id_masked: Mapped[str] = mapped_column(String(40), nullable=False)
    phone_encrypted: Mapped[str] = mapped_column(Text, nullable=False)
    phone_masked: Mapped[str] = mapped_column(String(40), nullable=False)
    phone_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)

    activity_sector: Mapped[str] = mapped_column(String(64), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="user", index=True)  # admin | specialist | advisor | user
    organization_id: Mapped[int | None] = mapped_column(ForeignKey("organizations.id"), nullable=True)

    totp_secret_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    totp_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    accepted_terms: Mapped[bool] = mapped_column(Boolean, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    organization: Mapped["Organization | None"] = relationship("Organization", back_populates="users")
    subscription: Mapped["Subscription | None"] = relationship(
        "Subscription",
        back_populates="user",
        foreign_keys="Subscription.user_id",
        uselist=False,
        cascade="all, delete-orphan",
    )
    consultations: Mapped[list["ConsultationRequest"]] = relationship(
        "ConsultationRequest",
        back_populates="user",
        foreign_keys="ConsultationRequest.user_id",
    )
    notifications: Mapped[list["Notification"]] = relationship(
        "Notification",
        back_populates="user",
        cascade="all, delete-orphan",
    )


class Subscription(Base):
    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, nullable=False)
    organization_id: Mapped[int | None] = mapped_column(ForeignKey("organizations.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="pending", index=True)  # pending | approved | rejected
    plan_name: Mapped[str] = mapped_column(String(64), default="enterprise_trade")
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    admin_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped["User"] = relationship("User", back_populates="subscription", foreign_keys=[user_id])


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    raw_demo_token: Mapped[str | None] = mapped_column(String(128), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ConsultationRequest(Base):
    __tablename__ = "consultation_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    organization_id: Mapped[int | None] = mapped_column(ForeignKey("organizations.id"), nullable=True)
    sector: Mapped[str] = mapped_column(String(64), nullable=False)
    topic: Mapped[str] = mapped_column(String(255), nullable=False)
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="new", index=True)  # new | in_review | answered
    advisor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    advisor_response: Mapped[str | None] = mapped_column(Text, nullable=True)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped["User"] = relationship("User", back_populates="consultations", foreign_keys=[user_id])
    advisor: Mapped["User | None"] = relationship("User", foreign_keys=[advisor_id])


class TradeCase(Base):
    __tablename__ = "trade_cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    reference_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    counterparty: Mapped[str] = mapped_column(String(255), nullable=False)
    commodity: Mapped[str] = mapped_column(String(255), nullable=False)
    incoterms: Mapped[str | None] = mapped_column(String(32), nullable=True)
    currency: Mapped[str] = mapped_column(String(12), default="USD")
    estimated_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), default="draft", index=True
    )  # draft | under_review | has_issues | ready_to_submit | closed
    owner_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    organization_id: Mapped[int | None] = mapped_column(ForeignKey("organizations.id"), nullable=True, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    organization: Mapped["Organization | None"] = relationship("Organization", back_populates="cases")
    owner: Mapped["User"] = relationship("User", foreign_keys=[owner_user_id])
    documents: Mapped[list["Document"]] = relationship(
        "Document", back_populates="trade_case", cascade="all, delete-orphan"
    )
    extracted_fields: Mapped[list["ExtractedField"]] = relationship(
        "ExtractedField", back_populates="trade_case", cascade="all, delete-orphan"
    )
    discrepancies: Mapped[list["Discrepancy"]] = relationship(
        "Discrepancy", back_populates="trade_case", cascade="all, delete-orphan"
    )
    risk_scores: Mapped[list["RiskScore"]] = relationship(
        "RiskScore", back_populates="trade_case", cascade="all, delete-orphan", order_by="desc(RiskScore.id)"
    )
    deadlines: Mapped[list["Deadline"]] = relationship(
        "Deadline", back_populates="trade_case", cascade="all, delete-orphan", order_by="Deadline.stage_order"
    )
    action_items: Mapped[list["ActionItem"]] = relationship(
        "ActionItem", back_populates="trade_case", cascade="all, delete-orphan", order_by="ActionItem.priority_rank"
    )
    whatif_scenarios: Mapped[list["WhatIfScenario"]] = relationship(
        "WhatIfScenario", back_populates="trade_case", cascade="all, delete-orphan", order_by="desc(WhatIfScenario.id)"
    )


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("trade_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    doc_type: Mapped[str] = mapped_column(
        String(40), nullable=False, index=True
    )  # invoice | packing_list | bill_of_lading | contract | permit
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    ocr_provider: Mapped[str] = mapped_column(String(48), default="local_pdf_ocr")
    ocr_status: Mapped[str] = mapped_column(String(32), default="completed")
    ocr_progress: Mapped[int] = mapped_column(Integer, default=100)
    page_count: Mapped[int] = mapped_column(Integer, default=1)
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    uploaded_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    trade_case: Mapped["TradeCase"] = relationship("TradeCase", back_populates="documents")
    fields: Mapped[list["ExtractedField"]] = relationship(
        "ExtractedField", back_populates="document", cascade="all, delete-orphan"
    )


class ExtractedField(Base):
    __tablename__ = "extracted_fields"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("trade_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    field_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    label_fa: Mapped[str] = mapped_column(String(120), nullable=False)
    label_en: Mapped[str] = mapped_column(String(120), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit: Mapped[str | None] = mapped_column(String(32), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.92)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    manually_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    source_page: Mapped[int] = mapped_column(Integer, default=1)
    bbox: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    trade_case: Mapped["TradeCase"] = relationship("TradeCase", back_populates="extracted_fields")
    document: Mapped["Document"] = relationship("Document", back_populates="fields")


class RuleDefinition(Base):
    __tablename__ = "rule_definitions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name_fa: Mapped[str] = mapped_column(String(200), nullable=False)
    name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    description_fa: Mapped[str] = mapped_column(Text, nullable=False)
    description_en: Mapped[str] = mapped_column(Text, nullable=False)
    target_fields: Mapped[list[str]] = mapped_column(JSONType, nullable=False)
    target_doc_types: Mapped[list[str]] = mapped_column(JSONType, nullable=False)
    comparison_type: Mapped[str] = mapped_column(
        String(48), nullable=False
    )  # numeric_tolerance | exact_normalized | currency_tolerance | fuzzy_entity | completeness
    tolerance: Mapped[float] = mapped_column(Float, default=0.0)  # e.g. 0.005 for 0.5%
    severity: Mapped[str] = mapped_column(String(24), default="major")  # critical | major | minor
    risk_weight: Mapped[int] = mapped_column(Integer, default=15)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    config_json: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Discrepancy(Base):
    __tablename__ = "discrepancies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("trade_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    rule_code: Mapped[str] = mapped_column(String(64), nullable=False)
    field_key: Mapped[str] = mapped_column(String(64), nullable=False)
    title_fa: Mapped[str] = mapped_column(String(255), nullable=False)
    title_en: Mapped[str] = mapped_column(String(255), nullable=False)
    description_fa: Mapped[str] = mapped_column(Text, nullable=False)
    description_en: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(24), nullable=False)  # critical | major | minor
    documents_involved: Mapped[list[str]] = mapped_column(JSONType, nullable=False)
    values_by_doc: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    diff_percent: Mapped[float | None] = mapped_column(Float, nullable=True)
    root_cause_fa: Mapped[str] = mapped_column(Text, nullable=False)
    root_cause_en: Mapped[str] = mapped_column(Text, nullable=False)
    root_document_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    impact_group: Mapped[str] = mapped_column(String(64), nullable=False)
    risk_points: Mapped[int] = mapped_column(Integer, default=10)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    trade_case: Mapped["TradeCase"] = relationship("TradeCase", back_populates="discrepancies")


class RiskScore(Base):
    __tablename__ = "risk_scores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("trade_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    total_score: Mapped[int] = mapped_column(Integer, nullable=False)
    level: Mapped[str] = mapped_column(String(24), nullable=False)  # low | medium | high
    breakdown: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False)
    explanation_fa: Mapped[str] = mapped_column(Text, nullable=False)
    explanation_en: Mapped[str] = mapped_column(Text, nullable=False)
    clearance_warning_fa: Mapped[str] = mapped_column(Text, nullable=False)
    clearance_warning_en: Mapped[str] = mapped_column(Text, nullable=False)
    high_risk_points_count: Mapped[int] = mapped_column(Integer, default=0)
    thresholds_json: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    trade_case: Mapped["TradeCase"] = relationship("TradeCase", back_populates="risk_scores")


class Deadline(Base):
    __tablename__ = "deadlines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("trade_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    stage_order: Mapped[int] = mapped_column(Integer, default=1)
    stage_key: Mapped[str] = mapped_column(
        String(48), nullable=False
    )  # order_registration | permit | shipment | arrival | declaration | clearance
    title_fa: Mapped[str] = mapped_column(String(120), nullable=False)
    title_en: Mapped[str] = mapped_column(String(120), nullable=False)
    due_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="pending"
    )  # completed | pending | has_issue | approaching
    days_remaining: Mapped[int] = mapped_column(Integer, default=14)
    alert_level: Mapped[str | None] = mapped_column(String(16), nullable=True)  # 7d | 3d | 1d | overdue
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    trade_case: Mapped["TradeCase"] = relationship("TradeCase", back_populates="deadlines")


class ActionItem(Base):
    __tablename__ = "action_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("trade_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    priority_rank: Mapped[int] = mapped_column(Integer, default=1)
    title_fa: Mapped[str] = mapped_column(String(255), nullable=False)
    title_en: Mapped[str] = mapped_column(String(255), nullable=False)
    description_fa: Mapped[str] = mapped_column(Text, nullable=False)
    description_en: Mapped[str] = mapped_column(Text, nullable=False)
    target_field_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    target_doc_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    suggested_value: Mapped[str | None] = mapped_column(String(255), nullable=True)
    affected_documents: Mapped[list[str]] = mapped_column(JSONType, nullable=False)
    resolves_discrepancy_count: Mapped[int] = mapped_column(Integer, default=1)
    risk_reduction: Mapped[int] = mapped_column(Integer, default=10)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False)

    trade_case: Mapped["TradeCase"] = relationship("TradeCase", back_populates="action_items")


class WhatIfScenario(Base):
    __tablename__ = "whatif_scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("trade_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    query_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    overrides_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False)
    previous_score: Mapped[int] = mapped_column(Integer, nullable=False)
    simulated_score: Mapped[int] = mapped_column(Integer, nullable=False)
    resolved_count: Mapped[int] = mapped_column(Integer, default=0)
    remaining_count: Mapped[int] = mapped_column(Integer, default=0)
    result_json: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    applied: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    trade_case: Mapped["TradeCase"] = relationship("TradeCase", back_populates="whatif_scenarios")


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(24), default="in_app")  # in_app | email
    category: Mapped[str] = mapped_column(String(48), default="system")
    title_fa: Mapped[str] = mapped_column(String(255), nullable=False)
    title_en: Mapped[str] = mapped_column(String(255), nullable=False)
    body_fa: Mapped[str] = mapped_column(Text, nullable=False)
    body_en: Mapped[str] = mapped_column(Text, nullable=False)
    link_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped["User"] = relationship("User", back_populates="notifications")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    actor_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    case_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    field_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    old_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    details_json: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
