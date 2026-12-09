"""
Real-time monotonic job progress tracker for OCR + RAG extraction.
Stage weights per page:
  - rendering/orientation: 10%
  - ocr: 40%
  - extraction: 30%
  - embedding: 15%
  - validation: 5%
"""
from __future__ import annotations

import uuid
from typing import Any

STAGE_WEIGHTS = {
    "rendering": 0.10,
    "ocr": 0.40,
    "extraction": 0.30,
    "embedding": 0.15,
    "validation": 0.05,
}

STAGE_LABELS_FA = {
    "rendering": "تصحیح چرخش و رندر صفحه",
    "ocr": "تشخیص متن (OCR)",
    "extraction": "استخراج هوشمند ردیف‌ها (RAG)",
    "embedding": "نمایه‌سازی و بردارسازی",
    "validation": "اعتبارسنجی و آماده‌سازی تطبیق",
    "done": "تحلیل کامل شد",
    "error": "خطا در پردازش",
    "cancelled": "لغو شد",
}

_JOBS: dict[str, dict[str, Any]] = {}
_ACTIVE_BY_CASE: dict[str, str] = {}


def create_job(case_id: int, doc_type: str, page_total: int) -> dict[str, Any]:
    job_id = uuid.uuid4().hex[:12]
    job = {
        "job_id": job_id,
        "case_id": case_id,
        "doc_type": doc_type,
        "status": "processing",
        "percent": 0,
        "stage": STAGE_LABELS_FA["rendering"],
        "page_done": 0,
        "page_total": max(1, page_total),
        "row_count": 0,
        "errors": [],
        "cancelled": False,
    }
    _JOBS[job_id] = job
    _ACTIVE_BY_CASE[f"{case_id}:{doc_type}"] = job_id
    return job


def update_job_stage(
    job_id: str,
    page_idx_1based: int,
    stage_key: str,
    completed_weight_in_page: float,
    row_count: int = 0,
    error: str | None = None,
) -> dict[str, Any] | None:
    job = _JOBS.get(job_id)
    if not job or job.get("cancelled"):
        return job
    total = max(1, job["page_total"])
    raw_pct = ((page_idx_1based - 1) + completed_weight_in_page) / total * 100.0
    # Monotonic, never reaches 100 until finish_job
    new_pct = min(99, max(job["percent"], int(round(raw_pct))))
    job["percent"] = new_pct
    job["page_done"] = page_idx_1based
    job["stage"] = STAGE_LABELS_FA.get(stage_key, stage_key)
    if row_count:
        job["row_count"] = row_count
    if error:
        job["errors"].append(error)
    return job


def finish_job(job_id: str, row_count: int, errors: list[str] | None = None) -> dict[str, Any] | None:
    job = _JOBS.get(job_id)
    if not job:
        return None
    if job.get("cancelled"):
        job["status"] = "cancelled"
        return job
    errs = errors or job.get("errors", [])
    job["errors"] = errs
    job["row_count"] = row_count
    job["page_done"] = job["page_total"]
    job["percent"] = 100
    job["status"] = "partial_error" if errs else "done"
    job["stage"] = (
        f"{len(errs)} صفحه با خطا یا خوانایی پایین"
        if errs
        else f"تحلیل کامل شد — {job['page_total']} صفحه، {row_count} ردیف استخراج شد"
    )
    return job


def cancel_job(job_id: str) -> dict[str, Any] | None:
    job = _JOBS.get(job_id)
    if not job:
        return None
    job["cancelled"] = True
    job["status"] = "cancelled"
    job["stage"] = STAGE_LABELS_FA["cancelled"]
    return job


def get_job(job_id: str) -> dict[str, Any] | None:
    return _JOBS.get(job_id)


def get_active_job(case_id: int, doc_type: str) -> dict[str, Any] | None:
    jid = _ACTIVE_BY_CASE.get(f"{case_id}:{doc_type}") or _ACTIVE_BY_CASE.get("0:active")
    if not jid:
        return None
    job = _JOBS.get(jid)
    if job and job.get("status") == "processing":
        return job
    return None
