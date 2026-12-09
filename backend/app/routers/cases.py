from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import random
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from ..services.line_item_rag_engine import (
    compare_invoice_with_packing_list,
    extract_line_items_from_document,
)

from ..config import settings
from ..database import get_db
from ..deps import assert_case_access, get_current_user, require_approved_subscription
from ..models import (
    ActionItem,
    AuditLog,
    Deadline,
    Discrepancy,
    Document,
    ExtractedField,
    RiskScore,
    TradeCase,
    User,
    WhatIfScenario,
)
from ..schemas import (
    DeadlineUpdateRequest,
    FieldPatchRequest,
    TradeCaseCreateRequest,
    TradeCaseStatusUpdateRequest,
    WhatIfRequest,
)
from ..services.case_orchestrator import (
    ensure_case_deadlines,
    get_active_rules_dicts,
    integration_event_bus,
    recalculate_trade_case,
)
from ..services.consistency_engine import FieldSnapshot, evaluate_consistency
from ..services.deadline_engine import refresh_deadline_metrics
from ..services.extraction_engine import (
    DOC_TYPE_LABELS,
    FIELD_DEFINITIONS,
    extraction_engine,
    normalize_field_value,
    render_document_page_png,
)
from ..services.pdf_generator import generate_case_report_pdf
from ..services.root_cause_engine import analyze_root_causes_and_actions
from ..services.whatif_engine import run_whatif_simulation
from ..storage import UploadSecurityError, storage_adapter, validate_and_scan_upload


router = APIRouter(tags=["Smart Trade Folder — Cases"])
VALID_DOC_TYPES = {"invoice", "packing_list", "bill_of_lading", "contract", "permit"}


def _serialize_risk(risk: RiskScore | None) -> dict[str, Any] | None:
    if not risk:
        return None
    return {
        "id": risk.id,
        "total_score": risk.total_score,
        "level": risk.level,
        "breakdown": risk.breakdown,
        "explanation_fa": risk.explanation_fa,
        "explanation_en": risk.explanation_en,
        "clearance_warning_fa": risk.clearance_warning_fa,
        "clearance_warning_en": risk.clearance_warning_en,
        "high_risk_points_count": risk.high_risk_points_count,
        "thresholds": risk.thresholds_json,
        "calculated_at": risk.calculated_at.isoformat(),
    }


def _serialize_document(doc: Document) -> dict[str, Any]:
    fa_lbl, en_lbl = DOC_TYPE_LABELS.get(doc.doc_type, (doc.doc_type, doc.doc_type))
    return {
        "id": doc.id,
        "case_id": doc.case_id,
        "doc_type": doc.doc_type,
        "doc_type_label_fa": fa_lbl,
        "doc_type_label_en": en_lbl,
        "original_filename": doc.original_filename,
        "mime_type": doc.mime_type,
        "file_size": doc.file_size,
        "ocr_provider": doc.ocr_provider,
        "ocr_status": doc.ocr_status,
        "ocr_progress": doc.ocr_progress,
        "page_count": doc.page_count,
        "created_at": doc.created_at.isoformat(),
        "fields": [
            {
                "id": f.id,
                "document_id": f.document_id,
                "doc_type": doc.doc_type,
                "field_key": f.field_key,
                "label_fa": f.label_fa,
                "label_en": f.label_en,
                "value": f.value,
                "normalized_value": f.normalized_value,
                "unit": f.unit,
                "confidence": f.confidence,
                "needs_review": f.needs_review,
                "manually_verified": f.manually_verified,
                "source_page": f.source_page,
                "bbox": f.bbox,
            }
            for f in doc.fields
        ],
    }


def build_full_case_payload(db: Session, tc: TradeCase) -> dict[str, Any]:
    docs = db.query(Document).filter(Document.case_id == tc.id).order_by(Document.id.asc()).all()
    discs = db.query(Discrepancy).filter(Discrepancy.case_id == tc.id).order_by(Discrepancy.risk_points.desc()).all()
    latest_risk = db.query(RiskScore).filter(RiskScore.case_id == tc.id).order_by(RiskScore.id.desc()).first()
    deadlines = db.query(Deadline).filter(Deadline.case_id == tc.id).order_by(Deadline.stage_order.asc()).all()
    actions = db.query(ActionItem).filter(ActionItem.case_id == tc.id).order_by(ActionItem.priority_rank.asc()).all()
    scenarios = (
        db.query(WhatIfScenario)
        .filter(WhatIfScenario.case_id == tc.id)
        .order_by(WhatIfScenario.id.desc())
        .limit(8)
        .all()
    )
    audits = (
        db.query(AuditLog)
        .filter(AuditLog.case_id == tc.id)
        .order_by(AuditLog.id.desc())
        .limit(30)
        .all()
    )

    return {
        "id": tc.id,
        "reference_code": tc.reference_code,
        "title": tc.title,
        "counterparty": tc.counterparty,
        "commodity": tc.commodity,
        "incoterms": tc.incoterms,
        "currency": tc.currency,
        "estimated_value": tc.estimated_value,
        "status": tc.status,
        "owner_user_id": tc.owner_user_id,
        "organization_id": tc.organization_id,
        "notes": tc.notes,
        "created_at": tc.created_at.isoformat(),
        "updated_at": tc.updated_at.isoformat(),
        "documents": [_serialize_document(d) for d in docs],
        "discrepancies": [
            {
                "id": d.id,
                "rule_code": d.rule_code,
                "field_key": d.field_key,
                "title_fa": d.title_fa,
                "title_en": d.title_en,
                "description_fa": d.description_fa,
                "description_en": d.description_en,
                "severity": d.severity,
                "documents_involved": d.documents_involved,
                "values_by_doc": d.values_by_doc,
                "diff_percent": d.diff_percent,
                "root_cause_fa": d.root_cause_fa,
                "root_cause_en": d.root_cause_en,
                "root_document_type": d.root_document_type,
                "impact_group": d.impact_group,
                "risk_points": d.risk_points,
            }
            for d in discs
        ],
        "latest_risk": _serialize_risk(latest_risk),
        "deadlines": [
            {
                "id": dl.id,
                "stage_order": dl.stage_order,
                "stage_key": dl.stage_key,
                "title_fa": dl.title_fa,
                "title_en": dl.title_en,
                "due_date": dl.due_date.isoformat(),
                "status": dl.status,
                "days_remaining": dl.days_remaining,
                "alert_level": dl.alert_level,
                "notes": dl.notes,
            }
            for dl in deadlines
        ],
        "actions": [
            {
                "id": a.id,
                "priority_rank": a.priority_rank,
                "title_fa": a.title_fa,
                "title_en": a.title_en,
                "description_fa": a.description_fa,
                "description_en": a.description_en,
                "target_field_key": a.target_field_key,
                "target_doc_type": a.target_doc_type,
                "suggested_value": a.suggested_value,
                "affected_documents": a.affected_documents,
                "resolves_discrepancy_count": a.resolves_discrepancy_count,
                "risk_reduction": a.risk_reduction,
                "is_completed": a.is_completed,
            }
            for a in actions
        ],
        "whatif_history": [
            {
                "id": s.id,
                "query_text": s.query_text,
                "overrides": s.overrides_json,
                "previous_score": s.previous_score,
                "simulated_score": s.simulated_score,
                "resolved_count": s.resolved_count,
                "remaining_count": s.remaining_count,
                "applied": s.applied,
                "created_at": s.created_at.isoformat(),
            }
            for s in scenarios
        ],
        "audit_logs": [
            {
                "id": log.id,
                "actor_email": log.actor_email,
                "action": log.action,
                "entity_type": log.entity_type,
                "field_name": log.field_name,
                "old_value": log.old_value,
                "new_value": log.new_value,
                "created_at": log.created_at.isoformat(),
            }
            for log in audits
        ],
    }


@router.get("/cases")
def list_cases(
    status_filter: str | None = Query(default=None, alias="status"),
    risk_level: str | None = Query(default=None),
    q: str | None = Query(default=None),
    user: User = Depends(require_approved_subscription),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    query = db.query(TradeCase)
    if user.role != "admin":
        if user.organization_id:
            query = query.filter(
                (TradeCase.owner_user_id == user.id) | (TradeCase.organization_id == user.organization_id)
            )
        else:
            query = query.filter(TradeCase.owner_user_id == user.id)

    if status_filter:
        query = query.filter(TradeCase.status == status_filter)
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.filter(
            TradeCase.title.ilike(term)
            | TradeCase.reference_code.ilike(term)
            | TradeCase.counterparty.ilike(term)
            | TradeCase.commodity.ilike(term)
        )

    cases = query.order_by(TradeCase.id.desc()).all()
    results: list[dict[str, Any]] = []
    for tc in cases:
        latest_risk = db.query(RiskScore).filter(RiskScore.case_id == tc.id).order_by(RiskScore.id.desc()).first()
        lvl = latest_risk.level if latest_risk else "low"
        if risk_level and lvl != risk_level:
            continue
        doc_count = db.query(Document).filter(Document.case_id == tc.id).count()
        disc_count = db.query(Discrepancy).filter(Discrepancy.case_id == tc.id).count()
        results.append({
            "id": tc.id,
            "reference_code": tc.reference_code,
            "title": tc.title,
            "counterparty": tc.counterparty,
            "commodity": tc.commodity,
            "incoterms": tc.incoterms,
            "currency": tc.currency,
            "estimated_value": tc.estimated_value,
            "status": tc.status,
            "document_count": doc_count,
            "discrepancy_count": disc_count,
            "risk_score": latest_risk.total_score if latest_risk else 0,
            "risk_level": lvl,
            "created_at": tc.created_at.isoformat(),
            "updated_at": tc.updated_at.isoformat(),
        })
    return results


@router.post("/cases", status_code=status.HTTP_201_CREATED)
def create_case(
    payload: TradeCaseCreateRequest,
    user: User = Depends(require_approved_subscription),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    count = db.query(TradeCase).count()
    ref_code = f"STF-2026-{101 + count + random.randint(1, 89)}"
    while db.query(TradeCase).filter(TradeCase.reference_code == ref_code).first():
        ref_code = f"STF-2026-{random.randint(200, 999)}"

    tc = TradeCase(
        reference_code=ref_code,
        title=payload.title.strip(),
        counterparty=payload.counterparty.strip(),
        commodity=payload.commodity.strip(),
        incoterms=(payload.incoterms or "CFR").strip().upper(),
        currency=(payload.currency or "USD").strip().upper(),
        estimated_value=payload.estimated_value,
        status="draft",
        owner_user_id=user.id,
        organization_id=user.organization_id,
        notes=payload.notes,
    )
    db.add(tc)
    db.flush()

    ensure_case_deadlines(db, tc)
    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_email=user.email,
            case_id=tc.id,
            entity_type="TradeCase",
            entity_id=tc.id,
            action="CASE_CREATED",
            new_value=tc.reference_code,
        )
    )
    recalculate_trade_case(db, tc)
    return build_full_case_payload(db, tc)


@router.get("/cases/sample-files")
def list_sample_files(
    _user: User = Depends(get_current_user),
) -> list[dict[str, str]]:
    files = sorted(settings.sample_docs_dir.glob("*.pdf"))
    return [
        {
            "filename": f.name,
            "download_url": f"/api/cases/sample-files/{f.name}",
            "size_kb": str(round(f.stat().st_size / 1024, 1)),
        }
        for f in files
    ]


@router.get("/cases/sample-files/{filename}")
def download_sample_file(filename: str) -> Response:
    safe = Path(filename).name
    target = settings.sample_docs_dir / safe
    if not target.exists():
        raise HTTPException(status_code=404, detail="Sample file not found")
    return Response(
        content=target.read_bytes(),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe}"'},
    )


@router.get("/cases/{case_id}")
def get_case_detail(
    case_id: int,
    user: User = Depends(require_approved_subscription),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    tc = assert_case_access(user, db.query(TradeCase).filter(TradeCase.id == case_id).first())
    return build_full_case_payload(db, tc)


@router.patch("/cases/{case_id}/status")
def update_case_status(
    case_id: int,
    payload: TradeCaseStatusUpdateRequest,
    user: User = Depends(require_approved_subscription),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    tc = assert_case_access(user, db.query(TradeCase).filter(TradeCase.id == case_id).first())
    allowed = {"draft", "under_review", "has_issues", "ready_to_submit", "closed"}
    if payload.status not in allowed:
        raise HTTPException(status_code=400, detail={"message_fa": "وضعیت نامعتبر است.", "message_en": "Invalid status."})

    old_st = tc.status
    tc.status = payload.status
    if payload.status in ("ready_to_submit", "closed"):
        tc.submitted_at = datetime.now(timezone.utc)
        integration_event_bus.emit(f"case.{payload.status}", {"case_id": tc.id, "reference_code": tc.reference_code})

    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_email=user.email,
            case_id=tc.id,
            entity_type="TradeCase",
            entity_id=tc.id,
            action="CASE_STATUS_CHANGED",
            field_name="status",
            old_value=old_st,
            new_value=payload.status,
        )
    )
    db.commit()
    return build_full_case_payload(db, tc)


def _ingest_document_into_case(
    db: Session,
    tc: TradeCase,
    user: User,
    doc_type: str,
    filename: str,
    content: bytes,
) -> Document:
    safe_name, mime_type, sha256_hex = validate_and_scan_upload(filename, content)
    ext = Path(safe_name).suffix.lower()

    # Replace existing document of the same type in this case so re-uploading an amended Packing List works cleanly!
    prev_docs = db.query(Document).filter(Document.case_id == tc.id, Document.doc_type == doc_type).all()
    for pd in prev_docs:
        storage_adapter.delete_document(pd.storage_key)
        db.delete(pd)
    db.flush()

    storage_key = storage_adapter.save_document(tc.id, ext, content)

    case_defaults = {
        "commodity_name": tc.commodity,
        "incoterms": tc.incoterms or "CFR",
        "currency": tc.currency or "USD",
        "buyer": tc.counterparty,
    }
    extracted_items, page_count, raw_text = extraction_engine.extract_document(
        content=content,
        mime_type=mime_type,
        doc_type=doc_type,
        case_defaults=case_defaults,
    )

    doc = Document(
        case_id=tc.id,
        doc_type=doc_type,
        original_filename=safe_name,
        storage_key=storage_key,
        mime_type=mime_type,
        file_size=len(content),
        sha256_hash=sha256_hex,
        ocr_provider=extraction_engine.ocr_adapter.name,
        ocr_status="completed",
        ocr_progress=100,
        page_count=page_count,
        raw_text=raw_text,
        uploaded_by_id=user.id,
    )
    db.add(doc)
    db.flush()

    for item in extracted_items:
        label_fa, label_en = FIELD_DEFINITIONS.get(item.field_key, (item.field_key, item.field_key))
        db.add(
            ExtractedField(
                case_id=tc.id,
                document_id=doc.id,
                field_key=item.field_key,
                label_fa=label_fa,
                label_en=label_en,
                value=item.value,
                normalized_value=item.normalized_value,
                unit=item.unit,
                confidence=item.confidence,
                needs_review=(item.confidence < 0.80),
                manually_verified=False,
                source_page=item.source_page,
                bbox=item.bbox,
            )
        )

    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_email=user.email,
            case_id=tc.id,
            entity_type="Document",
            entity_id=doc.id,
            action="DOCUMENT_UPLOADED_AND_EXTRACTED",
            field_name=doc_type,
            new_value=safe_name,
            details_json={"extracted_fields_count": len(extracted_items), "sha256": sha256_hex[:16]},
        )
    )
    db.flush()
    recalculate_trade_case(db, tc)
    return doc


@router.post("/cases/{case_id}/documents", status_code=status.HTTP_201_CREATED)
async def upload_case_document(
    case_id: int,
    doc_type: str = Form(...),
    file: UploadFile = File(...),
    user: User = Depends(require_approved_subscription),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    tc = assert_case_access(user, db.query(TradeCase).filter(TradeCase.id == case_id).first())
    if doc_type not in VALID_DOC_TYPES:
        raise HTTPException(
            status_code=400,
            detail={
                "message_fa": "نوع سند انتخاب‌شده معتبر نیست.",
                "message_en": "Invalid document type.",
            },
        )
    content = await file.read()
    try:
        doc = _ingest_document_into_case(db, tc, user, doc_type, file.filename or f"{doc_type}.pdf", content)
    except UploadSecurityError as exc:
        raise HTTPException(
            status_code=400,
            detail={"message_fa": exc.fa, "message_en": exc.en},
        ) from exc

    return {
        "document": _serialize_document(doc),
        "case": build_full_case_payload(db, tc),
    }


@router.post("/cases/{case_id}/load-sample-pack")
def load_sample_pack_into_case(
    case_id: int,
    user: User = Depends(require_approved_subscription),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Loads the 3 core test PDFs (Invoice 25,000 kg, Packing List 25,500 kg, B/L 25,000 kg) into the case."""
    tc = assert_case_access(user, db.query(TradeCase).filter(TradeCase.id == case_id).first())
    mapping = [
        ("invoice", "sample_invoice_25000kg.pdf"),
        ("packing_list", "sample_packing_list_25500kg.pdf"),
        ("bill_of_lading", "sample_bill_of_lading_25000kg.pdf"),
    ]
    for dtype, fname in mapping:
        fpath = settings.sample_docs_dir / fname
        if fpath.exists():
            _ingest_document_into_case(db, tc, user, dtype, fname, fpath.read_bytes())
    return build_full_case_payload(db, tc)


@router.get("/documents/{document_id}/preview.png")
def preview_document_page(
    document_id: int,
    page: int = Query(default=1, ge=1),
    user: User = Depends(require_approved_subscription),
    db: Session = Depends(get_db),
) -> Response:
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    tc = db.query(TradeCase).filter(TradeCase.id == doc.case_id).first()
    assert_case_access(user, tc)
    raw = storage_adapter.read_document(doc.storage_key)
    png_bytes = render_document_page_png(raw, doc.mime_type, page_number=page)
    return Response(content=png_bytes, media_type="image/png")


@router.get("/documents/{document_id}/download")
def download_document(
    document_id: int,
    user: User = Depends(require_approved_subscription),
    db: Session = Depends(get_db),
) -> Response:
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    tc = db.query(TradeCase).filter(TradeCase.id == doc.case_id).first()
    assert_case_access(user, tc)
    raw = storage_adapter.read_document(doc.storage_key)
    return Response(
        content=raw,
        media_type=doc.mime_type,
        headers={"Content-Disposition": f'inline; filename="{doc.original_filename}"'},
    )


@router.get("/cases/{case_id}/extraction")
def get_case_extraction(
    case_id: int,
    user: User = Depends(require_approved_subscription),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    tc = assert_case_access(user, db.query(TradeCase).filter(TradeCase.id == case_id).first())
    docs = db.query(Document).filter(Document.case_id == tc.id).order_by(Document.id.asc()).all()
    return {
        "case_id": tc.id,
        "documents": [_serialize_document(d) for d in docs],
    }


@router.patch("/fields/{field_id}")
def patch_extracted_field(
    field_id: int,
    payload: FieldPatchRequest,
    user: User = Depends(require_approved_subscription),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    field = db.query(ExtractedField).filter(ExtractedField.id == field_id).first()
    if not field:
        raise HTTPException(
            status_code=404,
            detail={"message_fa": "فیلد استخراج‌شده یافت نشد.", "message_en": "Extracted field not found."},
        )
    tc = assert_case_access(user, db.query(TradeCase).filter(TradeCase.id == field.case_id).first())

    old_val = field.value
    new_val = payload.value.strip()
    norm_val, inferred_unit = normalize_field_value(field.field_key, new_val, payload.unit or field.unit)

    field.value = new_val
    field.normalized_value = norm_val
    if payload.unit is not None:
        field.unit = payload.unit.strip() or None
    elif inferred_unit:
        field.unit = inferred_unit
    field.manually_verified = True
    field.needs_review = False
    field.confidence = 1.0

    doc = db.query(Document).filter(Document.id == field.document_id).first()
    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_email=user.email,
            case_id=tc.id,
            entity_type="ExtractedField",
            entity_id=field.id,
            action="FIELD_MANUALLY_EDITED",
            field_name=f"{doc.doc_type if doc else 'doc'}.{field.field_key}",
            old_value=old_val,
            new_value=new_val,
        )
    )
    db.flush()
    recalculate_trade_case(db, tc)

    return {
        "updated_field_id": field.id,
        "case": build_full_case_payload(db, tc),
    }


@router.get("/cases/{case_id}/comparison")
def get_case_comparison(
    case_id: int,
    user: User = Depends(require_approved_subscription),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    tc = assert_case_access(user, db.query(TradeCase).filter(TradeCase.id == case_id).first())
    docs = db.query(Document).filter(Document.case_id == tc.id).all()
    doc_type_by_id = {d.id: d.doc_type for d in docs}
    present = {d.doc_type for d in docs}
    fields = db.query(ExtractedField).filter(ExtractedField.case_id == tc.id).all()

    snapshots = [
        FieldSnapshot(
            doc_type=doc_type_by_id.get(f.document_id, "invoice"),
            field_key=f.field_key,
            value=f.value,
            normalized_value=f.normalized_value,
            unit=f.unit,
            confidence=f.confidence,
            manually_verified=f.manually_verified,
        )
        for f in fields
    ]
    rules = get_active_rules_dicts(db)
    _, matrix_rows = evaluate_consistency(snapshots, present, rules)

    ordered_cols = [d for d in ["invoice", "packing_list", "bill_of_lading", "contract", "permit"] if d in present]
    return {
        "case_id": tc.id,
        "document_columns": ordered_cols,
        "document_labels": {
            d: {"fa": DOC_TYPE_LABELS[d][0], "en": DOC_TYPE_LABELS[d][1]}
            for d in ordered_cols
        },
        "rows": matrix_rows,
    }


@router.get("/cases/{case_id}/risk")
def get_case_risk(
    case_id: int,
    user: User = Depends(require_approved_subscription),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    tc = assert_case_access(user, db.query(TradeCase).filter(TradeCase.id == case_id).first())
    latest = db.query(RiskScore).filter(RiskScore.case_id == tc.id).order_by(RiskScore.id.desc()).first()
    if not latest:
        recalculate_trade_case(db, tc)
        latest = db.query(RiskScore).filter(RiskScore.case_id == tc.id).order_by(RiskScore.id.desc()).first()
    return _serialize_risk(latest) or {}


@router.post("/cases/{case_id}/whatif")
def simulate_or_apply_whatif(
    case_id: int,
    payload: WhatIfRequest,
    user: User = Depends(require_approved_subscription),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    tc = assert_case_access(user, db.query(TradeCase).filter(TradeCase.id == case_id).first())
    docs = db.query(Document).filter(Document.case_id == tc.id).all()
    doc_type_by_id = {d.id: d.doc_type for d in docs}
    doc_by_type = {d.doc_type: d for d in docs}
    present = {d.doc_type for d in docs}

    fields = db.query(ExtractedField).filter(ExtractedField.case_id == tc.id).all()
    snapshots = [
        FieldSnapshot(
            doc_type=doc_type_by_id.get(f.document_id, "invoice"),
            field_key=f.field_key,
            value=f.value,
            normalized_value=f.normalized_value,
            unit=f.unit,
            confidence=f.confidence,
            manually_verified=f.manually_verified,
        )
        for f in fields
    ]

    deadlines = ensure_case_deadlines(db, tc)
    approaching_dls = [
        {"stage_key": d.stage_key, "title_fa": d.title_fa, "title_en": d.title_en, "days_remaining": d.days_remaining}
        for d in deadlines
        if d.status in ("approaching", "has_issue") and d.days_remaining <= 7
    ]
    low_conf_count = sum(1 for f in fields if f.confidence < 0.80 and not f.manually_verified)

    latest_risk = db.query(RiskScore).filter(RiskScore.case_id == tc.id).order_by(RiskScore.id.desc()).first()
    current_risk_dict = _serialize_risk(latest_risk) or {"total_score": 0, "level": "low"}

    discs = db.query(Discrepancy).filter(Discrepancy.case_id == tc.id).all()
    current_discs = [
        {
            "rule_code": d.rule_code,
            "field_key": d.field_key,
            "title_fa": d.title_fa,
            "title_en": d.title_en,
            "description_fa": d.description_fa,
            "description_en": d.description_en,
            "severity": d.severity,
            "documents_involved": d.documents_involved,
            "root_document_type": d.root_document_type,
            "risk_points": d.risk_points,
        }
        for d in discs
    ]

    explicit_overrides = [ov.model_dump() for ov in payload.overrides]
    rules = get_active_rules_dicts(db)

    sim_result = run_whatif_simulation(
        current_snapshots=snapshots,
        present_doc_types=present,
        rules=rules,
        approaching_deadlines=approaching_dls,
        unverified_low_conf_count=low_conf_count,
        current_risk=current_risk_dict,
        current_discrepancies=current_discs,
        explicit_overrides=explicit_overrides,
        query_text=payload.query_text,
    )

    scenario = WhatIfScenario(
        case_id=tc.id,
        created_by_id=user.id,
        query_text=payload.query_text,
        overrides_json=sim_result["interpreted_overrides"],
        previous_score=sim_result["previous_score"],
        simulated_score=sim_result["simulated_score"],
        resolved_count=sim_result["resolved_count"],
        remaining_count=sim_result["remaining_count"],
        result_json=sim_result,
        applied=payload.apply_permanently,
    )
    db.add(scenario)

    if payload.apply_permanently and sim_result["interpreted_overrides"]:
        for ov in sim_result["interpreted_overrides"]:
            dt = ov["document_type"]
            fk = ov["field_key"]
            new_v = str(ov["new_value"]).strip()
            target_doc = doc_by_type.get(dt)
            if not target_doc:
                continue
            existing_f = (
                db.query(ExtractedField)
                .filter(ExtractedField.document_id == target_doc.id, ExtractedField.field_key == fk)
                .first()
            )
            norm_v, inferred_u = normalize_field_value(fk, new_v, ov.get("unit"))
            if existing_f:
                old_v = existing_f.value
                existing_f.value = new_v
                existing_f.normalized_value = norm_v
                if inferred_u:
                    existing_f.unit = inferred_u
                existing_f.manually_verified = True
                existing_f.needs_review = False
                existing_f.confidence = 1.0
                db.add(
                    AuditLog(
                        actor_user_id=user.id,
                        actor_email=user.email,
                        case_id=tc.id,
                        entity_type="ExtractedField",
                        entity_id=existing_f.id,
                        action="WHATIF_SCENARIO_APPLIED",
                        field_name=f"{dt}.{fk}",
                        old_value=old_v,
                        new_value=new_v,
                    )
                )
        db.flush()
        recalculate_trade_case(db, tc)
    else:
        db.commit()

    return {
        "simulation": sim_result,
        "applied": payload.apply_permanently,
        "case": build_full_case_payload(db, tc) if payload.apply_permanently else None,
    }


@router.get("/cases/{case_id}/timeline")
def get_case_timeline(
    case_id: int,
    user: User = Depends(require_approved_subscription),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    tc = assert_case_access(user, db.query(TradeCase).filter(TradeCase.id == case_id).first())
    deadlines = ensure_case_deadlines(db, tc)
    db.commit()
    return [
        {
            "id": dl.id,
            "stage_order": dl.stage_order,
            "stage_key": dl.stage_key,
            "title_fa": dl.title_fa,
            "title_en": dl.title_en,
            "due_date": dl.due_date.isoformat(),
            "status": dl.status,
            "days_remaining": dl.days_remaining,
            "alert_level": dl.alert_level,
            "notes": dl.notes,
        }
        for dl in deadlines
    ]


@router.patch("/cases/{case_id}/timeline/{deadline_id}")
def update_case_deadline(
    case_id: int,
    deadline_id: int,
    payload: DeadlineUpdateRequest,
    user: User = Depends(require_approved_subscription),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    tc = assert_case_access(user, db.query(TradeCase).filter(TradeCase.id == case_id).first())
    dl = db.query(Deadline).filter(Deadline.id == deadline_id, Deadline.case_id == tc.id).first()
    if not dl:
        raise HTTPException(status_code=404, detail="Deadline milestone not found")

    if payload.due_date is not None:
        dl.due_date = payload.due_date
    if payload.status is not None and payload.status in ("completed", "pending", "has_issue", "approaching"):
        dl.status = payload.status
    if payload.notes is not None:
        dl.notes = payload.notes

    new_st, days_rem, alert_lvl = refresh_deadline_metrics(dl.due_date, dl.status)
    dl.status = new_st
    dl.days_remaining = days_rem
    dl.alert_level = alert_lvl

    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_email=user.email,
            case_id=tc.id,
            entity_type="Deadline",
            entity_id=dl.id,
            action="DEADLINE_UPDATED",
            field_name=dl.stage_key,
            new_value=dl.status,
        )
    )
    recalculate_trade_case(db, tc)
    return build_full_case_payload(db, tc)


@router.get("/cases/{case_id}/actions")
def get_case_actions(
    case_id: int,
    user: User = Depends(require_approved_subscription),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    tc = assert_case_access(user, db.query(TradeCase).filter(TradeCase.id == case_id).first())
    docs = db.query(Document).filter(Document.case_id == tc.id).all()
    doc_type_by_id = {d.id: d.doc_type for d in docs}
    present = {d.doc_type for d in docs}
    fields = db.query(ExtractedField).filter(ExtractedField.case_id == tc.id).all()
    snapshots = [
        FieldSnapshot(
            doc_type=doc_type_by_id.get(f.document_id, "invoice"),
            field_key=f.field_key,
            value=f.value,
            normalized_value=f.normalized_value,
            unit=f.unit,
            confidence=f.confidence,
            manually_verified=f.manually_verified,
        )
        for f in fields
    ]
    detected, _ = evaluate_consistency(snapshots, present, get_active_rules_dicts(db))
    _, impact_network, _ = analyze_root_causes_and_actions(detected)
    actions = db.query(ActionItem).filter(ActionItem.case_id == tc.id).order_by(ActionItem.priority_rank.asc()).all()

    return {
        "case_id": tc.id,
        "impact_network": impact_network,
        "actions": [
            {
                "id": a.id,
                "priority_rank": a.priority_rank,
                "title_fa": a.title_fa,
                "title_en": a.title_en,
                "description_fa": a.description_fa,
                "description_en": a.description_en,
                "target_field_key": a.target_field_key,
                "target_doc_type": a.target_doc_type,
                "suggested_value": a.suggested_value,
                "affected_documents": a.affected_documents,
                "resolves_discrepancy_count": a.resolves_discrepancy_count,
                "risk_reduction": a.risk_reduction,
                "is_completed": a.is_completed,
            }
            for a in actions
        ],
    }


@router.get("/cases/{case_id}/report.pdf")
def download_case_pdf_report(
    case_id: int,
    lang: str = Query(default="fa"),
    user: User = Depends(require_approved_subscription),
    db: Session = Depends(get_db),
) -> Response:
    tc = assert_case_access(user, db.query(TradeCase).filter(TradeCase.id == case_id).first())
    case_payload = build_full_case_payload(db, tc)
    comp_payload = get_case_comparison(case_id=tc.id, user=user, db=db)
    report_lang = "en" if lang == "en" else "fa"
    pdf_bytes = generate_case_report_pdf(case_payload, comp_payload, lang=report_lang)

    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_email=user.email,
            case_id=tc.id,
            entity_type="TradeCase",
            entity_id=tc.id,
            action="PDF_REPORT_GENERATED",
            new_value=report_lang,
        )
    )
    db.commit()

    filename = f"ZAGROUS_{tc.reference_code}_{report_lang}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/cases/{case_id}/line-items/{doc_type}")
def get_case_line_items(
    case_id: int,
    doc_type: str,
    user: User = Depends(require_approved_subscription),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if doc_type not in ("packing_list", "invoice"):
        raise HTTPException(status_code=400, detail="doc_type must be packing_list or invoice")
    tc = db.query(TradeCase).filter(TradeCase.id == case_id).first()
    if not tc:
        raise HTTPException(status_code=404, detail="Trade case not found")
    assert_case_access(user, tc)
    doc = (
        db.query(Document)
        .filter(Document.case_id == tc.id, Document.doc_type == doc_type)
        .order_by(Document.id.desc())
        .first()
    )
    if not doc:
        return {"document_id": None, "doc_type": doc_type, "filename": None, "items": []}

    fields = [
        {"field_key": f.field_key, "field_value": f.value}
        for f in doc.fields
    ]
    items = extract_line_items_from_document(doc.raw_text, fields)
    words = [w for w in (doc.raw_text or "").split() if w.strip()]
    word_count = len(words)
    page_count = doc.page_count or 1
    ocr_confidence = 98 if word_count >= 15 else (min(95, word_count * 6) if word_count > 0 else 0)
    if not items and page_count > 1:
        per_page_words = max(1, word_count // page_count)
        items = [
            {
                "row_number": p,
                "item_name": f"صفحه {p} — {doc.original_filename}",
                "hs_code": "",
                "quantity": 1,
                "unit": "PAGE",
                "gross_weight_kg": None,
                "word_count": per_page_words,
                "page_count": 1,
                "ocr_confidence": ocr_confidence,
            }
            for p in range(1, page_count + 1)
        ]
    return {
        "document_id": doc.id,
        "doc_type": doc_type,
        "filename": doc.original_filename,
        "word_count": word_count,
        "page_count": page_count,
        "ocr_confidence": ocr_confidence,
        "items": items,
    }


@router.post("/cases/{case_id}/compare-pl-invoice")
def compare_case_pl_invoice(
    case_id: int,
    payload: dict[str, Any] | None = None,
    user: User = Depends(require_approved_subscription),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    tc = db.query(TradeCase).filter(TradeCase.id == case_id).first()
    if not tc:
        raise HTTPException(status_code=404, detail="Trade case not found")
    assert_case_access(user, tc)
    body = payload or {}

    pl_items = body.get("packing_list_items")
    pl_doc = (
        db.query(Document)
        .filter(Document.case_id == tc.id, Document.doc_type == "packing_list")
        .order_by(Document.id.desc())
        .first()
    )
    if pl_doc and (
        not pl_items
        or all(str(r.get("item_name", "")).startswith("صفحه ") or r.get("item_name") == "packing list" for r in pl_items)
    ):
        pl_items = extract_line_items_from_document(
            pl_doc.raw_text,
            [{"field_key": f.field_key, "field_value": f.value} for f in pl_doc.fields],
        )
    pl_items = pl_items or []

    inv_items = body.get("invoice_items")
    inv_doc = (
        db.query(Document)
        .filter(Document.case_id == tc.id, Document.doc_type == "invoice")
        .order_by(Document.id.desc())
        .first()
    )
    if inv_doc and (
        not inv_items
        or all(str(r.get("item_name", "")).startswith("صفحه ") or r.get("item_name") == "فاکتور خرید" for r in inv_items)
    ):
        inv_items = extract_line_items_from_document(
            inv_doc.raw_text,
            [{"field_key": f.field_key, "field_value": f.value} for f in inv_doc.fields],
        )
    inv_items = inv_items or []

    result = compare_invoice_with_packing_list(pl_items, inv_items)
    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_email=user.email,
            case_id=tc.id,
            entity_type="TradeCase",
            entity_id=tc.id,
            action="PL_INVOICE_LINE_COMPARISON",
            new_value=f"err={result['overall_error_probability']}%, discrepancies={result['discrepancy_count']}, missing={result['missing_from_invoice_count']}",
        )
    )
    db.commit()
    return result


@router.post("/cases/{case_id}/confirm-pl-invoice")
def confirm_case_pl_invoice(
    case_id: int,
    payload: dict[str, Any] | None = None,
    user: User = Depends(require_approved_subscription),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    tc = db.query(TradeCase).filter(TradeCase.id == case_id).first()
    if not tc:
        raise HTTPException(status_code=404, detail="Trade case not found")
    assert_case_access(user, tc)
    summary = (payload or {}).get("summary", "Confirmed by user")
    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_email=user.email,
            case_id=tc.id,
            entity_type="TradeCase",
            entity_id=tc.id,
            action="PL_INVOICE_COMPARISON_CONFIRMED",
            new_value=str(summary)[:250],
        )
    )
    db.commit()
    return {
        "confirmed": True,
        "message_fa": "گزارش تطبیق Packing List و فاکتور تایید شد و پرونده به مرحله بعد منتقل گردید.",
        "message_en": "Packing List & Invoice comparison confirmed. Proceeding to next step.",
    }


@router.get("/{case_id}/jobs/{job_id}/progress")
def get_case_job_progress(
    case_id: int,
    job_id: str,
    user: User = Depends(get_current_user),
):
    from ..services.progress_tracker import get_job
    job = get_job(job_id)
    if not job or job.get("case_id") != case_id:
        return {"job_id": job_id, "status": "not_found", "percent": 0, "stage": "", "page_done": 0, "page_total": 0, "errors": []}
    return job


@router.get("/{case_id}/jobs/active/{doc_type}")
def get_active_case_job(
    case_id: int,
    doc_type: str,
    user: User = Depends(get_current_user),
):
    from ..services.progress_tracker import get_active_job
    job = get_active_job(case_id, doc_type)
    return job or {"status": "idle", "percent": 0, "stage": "", "page_done": 0, "page_total": 0, "errors": []}


@router.post("/{case_id}/jobs/{job_id}/cancel")
def cancel_case_job(
    case_id: int,
    job_id: str,
    user: User = Depends(get_current_user),
):
    from ..services.progress_tracker import cancel_job
    job = cancel_job(job_id)
    return job or {"status": "cancelled", "percent": 0}


@router.post("/{case_id}/export-reconciliation-xlsx")
def export_reconciliation_xlsx(
    case_id: int,
    payload: dict[str, Any],
    user: User = Depends(get_current_user),
):
    """Export reconciliation report in the exact 4-sheet structure of Report.xlsx."""
    import io
    import openpyxl
    from fastapi.responses import StreamingResponse

    wb = openpyxl.Workbook()
    # 1. Summary
    ws_sum = wb.active
    ws_sum.title = "Summary"
    ws_sum.append(["خلاصه تطبیق Packing List و Material Balance"])
    ws_sum.append([])
    ws_sum.append(["وزن فیلدها در «درصد تغییر کل ردیف» (قابل‌تغییر)"])
    ws_sum.append(["پارامتر", "مقدار"])
    ws_sum.append(["وزن اختلاف وزن (Weight)", 0.4])
    ws_sum.append(["وزن اختلاف Mark No.", 0.3])
    ws_sum.append(["وزن اختلاف شرح کالا (Description)", 0.2])
    ws_sum.append(["وزن اختلاف Container", 0.1])

    # 2. Matched_Items
    ws_match = wb.create_sheet("Matched_Items")
    ws_match.append(["تطبیق ردیف‌های Packing List با فاکتور (Material Balance)"])
    ws_match.append([
        "#", "صفحه PL", "Container (PL)", "Mark / New Box ID (PL)",
        "شرح (PL)", "Gross kg (PL)", "Row فاکتور", "Container (فاکتور)",
        "Mark (فاکتور)", "وزن فاکتور kg", "اختلاف وزن %", "وضعیت",
    ])
    for idx, it in enumerate(payload.get("matched_with_discrepancies", []), 1):
        ws_match.append([
            idx,
            it.get("pl_page") or "",
            it.get("pl_packing_code") or it.get("packing_code") or "",
            it.get("box_id") or "",
            it.get("item_title") or "",
            it.get("pl_weight_kg") or "",
            it.get("inv_row") or "",
            it.get("packing_code") or "",
            it.get("box_id") or "",
            it.get("inv_weight_kg") or "",
            it.get("error_probability") or 0,
            it.get("status") or "OK",
        ])

    # 3. Invoice_Only
    ws_inv = wb.create_sheet("Invoice_Only")
    ws_inv.append(["ردیف‌های فاکتور که در Packing List نیستند (تیک صورتی)"])
    ws_inv.append(["Row فاکتور", "Part", "Container (فاکتور — خوانش اسکن)", "وزن ردیف kg", "وضعیت", "توضیح"])
    for it in payload.get("in_invoice_not_in_pl", []):
        ws_inv.append([
            it.get("inv_row") or "",
            it.get("part_no") or "",
            it.get("packing_code") or "",
            it.get("gross_weight_kg") or "",
            "🩷 فقط در فاکتور",
            it.get("result_text") or "در Packing List یافت نشد",
        ])

    # 4. PL_Only
    ws_pl = wb.create_sheet("PL_Only")
    ws_pl.append(["ردیف‌های Packing List که در فاکتور نیستند (تیک قرمز)"])
    ws_pl.append(["Container", "Mark", "شرح", "Gross kg", "وضعیت"])
    pl_only = payload.get("in_pl_not_in_invoice", [])
    if not pl_only:
        ws_pl.append(["— موردی یافت نشد —"])
    else:
        for it in pl_only:
            ws_pl.append([
                it.get("packing_code") or "",
                it.get("box_id") or "",
                it.get("item_title") or "",
                it.get("gross_weight_kg") or "",
                "🔴 فقط در PL",
            ])

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="Report_case_{case_id}.xlsx"'},
    )

