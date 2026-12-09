from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any


TIMELINE_STAGES: list[tuple[int, str, str, str, int]] = [
    (1, "order_registration", "ثبت سفارش بازرگانی", "Trade Order Registration", -12),
    (2, "permit", "اخذ مجوزهای فنی و استاندارد", "Technical & Regulatory Permits", -5),
    (3, "shipment", "حمل و صدور بارنامه", "Cargo Shipment & B/L Issuance", 3),
    (4, "arrival", "ورود کالا به بندر / گمرک مقصد", "Vessel / Cargo Arrival at Port", 10),
    (5, "declaration", "اظهار گمرکی و ارزیابی", "Customs Declaration & Assessment", 14),
    (6, "clearance", "ترخیص نهایی و خروج کالا", "Final Customs Clearance", 18),
]


def build_default_deadlines(reference_time: datetime | None = None) -> list[dict[str, Any]]:
    now = reference_time or datetime.now(timezone.utc)
    items: list[dict[str, Any]] = []
    for order, key, title_fa, title_en, offset_days in TIMELINE_STAGES:
        due = now + timedelta(days=offset_days)
        if offset_days < 0:
            status = "completed"
            alert_level = None
        elif offset_days <= 1:
            status = "approaching"
            alert_level = "1d"
        elif offset_days <= 3:
            status = "approaching"
            alert_level = "3d"
        elif offset_days <= 7:
            status = "approaching"
            alert_level = "7d"
        else:
            status = "pending"
            alert_level = None

        items.append({
            "stage_order": order,
            "stage_key": key,
            "title_fa": title_fa,
            "title_en": title_en,
            "due_date": due,
            "status": status,
            "days_remaining": offset_days,
            "alert_level": alert_level,
            "notes": None,
        })
    return items


def refresh_deadline_metrics(
    due_date: datetime,
    current_status: str,
    now: datetime | None = None,
) -> tuple[str, int, str | None]:
    """Computes days_remaining, updated status, and alert_level (7d, 3d, 1d, overdue)."""
    ref = now or datetime.now(timezone.utc)
    if due_date.tzinfo is None:
        due_date = due_date.replace(tzinfo=timezone.utc)
    delta_days = int(round((due_date - ref).total_seconds() / 86400.0))

    if current_status == "completed":
        return "completed", delta_days, None

    if delta_days < 0:
        return "has_issue", delta_days, "overdue"
    if delta_days <= 1:
        return ("has_issue" if current_status == "has_issue" else "approaching"), delta_days, "1d"
    if delta_days <= 3:
        return ("has_issue" if current_status == "has_issue" else "approaching"), delta_days, "3d"
    if delta_days <= 7:
        return ("has_issue" if current_status == "has_issue" else "approaching"), delta_days, "7d"

    return current_status, delta_days, None
