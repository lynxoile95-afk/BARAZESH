from __future__ import annotations

from datetime import datetime, timezone
import io
import math
from pathlib import Path
from typing import Any

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
ASSETS_FONTS_DIR = ASSETS_DIR / "fonts"
REGULAR_FONT_PATH = ASSETS_FONTS_DIR / "Vazirmatn-Regular.ttf"
BOLD_FONT_PATH = ASSETS_FONTS_DIR / "Vazirmatn-Bold.ttf"
ZAGROUS_EMBLEM_PATH = ASSETS_DIR / "zagrous-emblem.png"

_FONTS_REGISTERED = False


def ensure_pdf_fonts() -> tuple[str, str]:
    global _FONTS_REGISTERED
    if not _FONTS_REGISTERED and REGULAR_FONT_PATH.exists() and BOLD_FONT_PATH.exists():
        pdfmetrics.registerFont(TTFont("Vazirmatn", str(REGULAR_FONT_PATH)))
        pdfmetrics.registerFont(TTFont("Vazirmatn-Bold", str(BOLD_FONT_PATH)))
        _FONTS_REGISTERED = True
    if _FONTS_REGISTERED:
        return "Vazirmatn", "Vazirmatn-Bold"
    return "Helvetica", "Helvetica-Bold"


# Exact Isfahan Turquoise (Naqsh-e Jahan) Palette
C_TURQUOISE = colors.HexColor("#0E8C9B")
C_TURQUOISE_LIGHT = colors.HexColor("#3CC4CF")
C_LAPIS = colors.HexColor("#1B3A8C")
C_GOLD = colors.HexColor("#C9A227")
C_CREAM = colors.HexColor("#F6EFDF")
C_SURFACE = colors.HexColor("#FFFDF8")
C_EMERALD = colors.HexColor("#1F7A5C")
C_TERRACOTTA = colors.HexColor("#A8452A")
C_INK = colors.HexColor("#14222E")
C_MUTED = colors.HexColor("#526577")

EN_TO_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def to_persian_digits(text: str) -> str:
    return str(text).translate(EN_TO_FA_DIGITS)


def gregorian_to_jalali(gy: int, gm: int, gd: int) -> tuple[int, int, int]:
    """Exact Gregorian to Solar Hijri (Jalali/Shamsi) conversion."""
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    if gm > 2:
        gy2 = gy + 1
    else:
        gy2 = gy
    days = (
        355666
        + (365 * gy)
        + ((gy2 + 3) // 4)
        - ((gy2 + 99) // 100)
        + ((gy2 + 399) // 400)
        + gd
        + g_d_m[gm - 1]
    )
    jy = -1595 + (33 * (days // 12053))
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        jm = 1 + (days // 31)
        jd = 1 + (days % 31)
    else:
        jm = 7 + ((days - 186) // 30)
        jd = 1 + ((days - 186) % 30)
    return jy, jm, jd


def format_date_localized(dt: datetime | None, lang: str = "fa") -> str:
    if not dt:
        return "—"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    if lang == "fa":
        jy, jm, jd = gregorian_to_jalali(dt.year, dt.month, dt.day)
        return to_persian_digits(f"{jy:04d}/{jm:02d}/{jd:02d}")
    return dt.strftime("%Y-%m-%d")


def shape_rtl(text: str, lang: str = "fa") -> str:
    s = str(text or "")
    if lang == "fa":
        s = to_persian_digits(s)
        reshaped = arabic_reshaper.reshape(s)
        return get_display(reshaped)
    return s


def _draw_shamsa_emblem(c: canvas.Canvas, cx: float, cy: float, r: float) -> None:
    """Draws the official ZAGROUS BARAZESH emblem (with geometric Shamsa fallback)."""
    if ZAGROUS_EMBLEM_PATH.exists():
        try:
            c.saveState()
            c.drawImage(
                str(ZAGROUS_EMBLEM_PATH),
                cx - r * 1.15,
                cy - r * 1.15,
                width=r * 2.3,
                height=r * 2.3,
                mask="auto",
                preserveAspectRatio=True,
            )
            c.restoreState()
            return
        except Exception:
            c.restoreState()

    c.saveState()
    c.setStrokeColor(C_GOLD)
    c.setFillColor(C_TURQUOISE)
    c.setLineWidth(1.2)
    pts1 = []
    pts2 = []
    for i in range(4):
        a1 = math.radians(45 + i * 90)
        a2 = math.radians(i * 90)
        pts1.append((cx + r * math.cos(a1), cy + r * math.sin(a1)))
        pts2.append((cx + r * math.cos(a2), cy + r * math.sin(a2)))

    for pts in (pts1, pts2):
        p = c.beginPath()
        p.moveTo(*pts[0])
        for x, y in pts[1:]:
            p.lineTo(x, y)
        p.close()
        c.drawPath(p, fill=1, stroke=1)

    c.setFillColor(C_LAPIS)
    c.circle(cx, cy, r * 0.48, fill=1, stroke=1)
    c.setFillColor(C_GOLD)
    c.circle(cx, cy, r * 0.18, fill=1, stroke=0)
    c.restoreState()


def _draw_page_chrome(c: canvas.Canvas, width: float, height: float, lang: str, page_num: int) -> None:
    font_reg, font_bold = ensure_pdf_fonts()
    # Warm plaster subtle outer frame
    c.saveState()
    c.setFillColor(C_SURFACE)
    c.rect(0, 0, width, height, fill=1, stroke=0)

    # Outer Girih-inspired double border in Turquoise & Gold
    c.setStrokeColor(C_TURQUOISE)
    c.setLineWidth(1.5)
    c.rect(18, 18, width - 36, height - 36, fill=0, stroke=1)
    c.setStrokeColor(C_GOLD)
    c.setLineWidth(0.7)
    c.rect(22, 22, width - 44, height - 44, fill=0, stroke=1)

    # Footer
    c.setFont(font_reg, 8.5)
    c.setFillColor(C_MUTED)
    footer_txt = (
        f"پلتفرم هوشمند تجارت جهانی ZAGROUS BARAZESH — پرونده هوشمند تجاری | صفحه {page_num}"
        if lang == "fa"
        else f"ZAGROUS BARAZESH AI-Powered Global Trade Platform — Smart Trade Folder | Page {page_num}"
    )
    c.drawCentredString(width / 2.0, 28, shape_rtl(footer_txt, lang))
    c.restoreState()


def generate_case_report_pdf(
    case_payload: dict[str, Any],
    comparison_payload: dict[str, Any],
    lang: str = "fa",
) -> bytes:
    """Generates the branded ZAGROUS Isfahan Turquoise PDF verification & risk report."""
    font_reg, font_bold = ensure_pdf_fonts()
    buf = io.BytesIO()
    width, height = A4
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(f"ZAGROUS Smart Trade Folder - {case_payload['reference_code']}")

    page_num = 1
    _draw_page_chrome(c, width, height, lang, page_num)

    # Lapis & Turquoise Mihrab Header Banner
    c.saveState()
    c.setFillColor(C_LAPIS)
    c.roundRect(30, height - 112, width - 60, 78, 8, fill=1, stroke=0)
    c.setStrokeColor(C_GOLD)
    c.setLineWidth(1.3)
    c.line(30, height - 112, width - 30, height - 112)

    _draw_shamsa_emblem(c, 64 if lang == "en" else width - 64, height - 73, 21)

    c.setFillColor(colors.white)
    c.setFont(font_bold, 15)
    title_str = (
        "گزارش هوشمند تطبیق اسناد و ارزیابی ریسک تجاری — ZAGROUS"
        if lang == "fa"
        else "ZAGROUS — Smart Trade Folder Verification & Risk Report"
    )
    if lang == "fa":
        c.drawRightString(width - 98, height - 65, shape_rtl(title_str, lang))
        c.setFont(font_reg, 9.5)
        c.setFillColor(C_CREAM)
        sub_str = f"کد پرونده: {case_payload['reference_code']}   |   تاریخ گزارش: {format_date_localized(datetime.now(timezone.utc), lang)}"
        c.drawRightString(width - 98, height - 86, shape_rtl(sub_str, lang))
    else:
        c.drawString(98, height - 65, title_str)
        c.setFont(font_reg, 9.5)
        c.setFillColor(C_CREAM)
        sub_str = f"Case Ref: {case_payload['reference_code']}   |   Generated: {format_date_localized(datetime.now(timezone.utc), lang)}"
        c.drawString(98, height - 86, sub_str)
    c.restoreState()

    y = height - 134

    def check_page_break(needed: float = 90.0) -> None:
        nonlocal y, page_num
        if y - needed < 48:
            c.showPage()
            page_num += 1
            _draw_page_chrome(c, width, height, lang, page_num)
            y = height - 48

    def draw_section_heading(fa_txt: str, en_txt: str) -> None:
        nonlocal y
        check_page_break(55)
        c.saveState()
        c.setFillColor(C_CREAM)
        c.roundRect(34, y - 20, width - 68, 24, 4, fill=1, stroke=0)
        c.setStrokeColor(C_GOLD)
        c.setLineWidth(1.0)
        c.line(34, y - 20, width - 34, y - 20)
        c.setFillColor(C_LAPIS)
        c.setFont(font_bold, 11)
        label = shape_rtl(fa_txt if lang == "fa" else en_txt, lang)
        if lang == "fa":
            c.drawRightString(width - 44, y - 13, label)
        else:
            c.drawString(44, y - 13, label)
        c.restoreState()
        y -= 32

    def draw_aligned_line(text: str, font_name: str = font_reg, size: float = 9.2, color: Any = C_INK, indent: float = 42.0) -> None:
        nonlocal y
        # Wrap long lines to ~92 chars
        words = str(text).split()
        lines_out: list[str] = []
        curr = ""
        for w in words:
            if len(curr) + len(w) + 1 <= 88:
                curr = f"{curr} {w}".strip()
            else:
                lines_out.append(curr)
                curr = w
        if curr:
            lines_out.append(curr)

        for ln in lines_out:
            check_page_break(22)
            c.setFont(font_name, size)
            c.setFillColor(color)
            rendered = shape_rtl(ln, lang)
            if lang == "fa":
                c.drawRightString(width - indent, y, rendered)
            else:
                c.drawString(indent, y, rendered)
            y -= size + 5

    # Section 1: Case Overview & Toranj Risk Medallion
    draw_section_heading("۱. خلاصه پرونده و امتیاز ریسک (ترنج ارزیابی)", "1. Trade Case Summary & Risk Score")

    risk = case_payload.get("latest_risk") or {"total_score": 0, "level": "low", "breakdown": []}
    score_val = int(risk.get("total_score", 0))
    level_val = risk.get("level", "low")
    ring_color = C_EMERALD if level_val == "low" else (C_GOLD if level_val == "medium" else C_TERRACOTTA)

    # Draw Risk Medallion Box
    med_x = 76 if lang == "fa" else width - 76
    med_y = y - 28
    c.saveState()
    c.setStrokeColor(ring_color)
    c.setLineWidth(3.2)
    c.setFillColor(C_CREAM)
    c.circle(med_x, med_y, 28, fill=1, stroke=1)
    c.setFont(font_bold, 15)
    c.setFillColor(ring_color)
    c.drawCentredString(med_x, med_y - 2, shape_rtl(f"{score_val}/100", lang))
    lvl_label = {"low": ("کم", "LOW"), "medium": ("متوسط", "MEDIUM"), "high": ("بالا", "HIGH")}.get(level_val, ("کم", "LOW"))
    c.setFont(font_bold, 8)
    c.drawCentredString(med_x, med_y - 15, shape_rtl(lvl_label[0] if lang == "fa" else lvl_label[1], lang))
    c.restoreState()

    status_map = {
        "draft": ("پیش‌نویس", "Draft"),
        "under_review": ("در حال بررسی", "Under Review"),
        "has_issues": ("دارای مشکل", "Has Issues"),
        "ready_to_submit": ("آماده ارسال", "Ready to Submit"),
        "closed": ("بسته‌شده", "Closed"),
    }
    st_fa, st_en = status_map.get(case_payload.get("status", "draft"), ("در حال بررسی", "Under Review"))

    if lang == "fa":
        draw_aligned_line(f"عنوان معامله: {case_payload['title']}", font_bold, 10)
        draw_aligned_line(f"طرف تجاری: {case_payload['counterparty']}   |   کالا: {case_payload['commodity']}")
        draw_aligned_line(f"شرایط تحویل: {case_payload.get('incoterms') or '—'}   |   وضعیت پرونده: {st_fa}")
        if risk.get("clearance_warning_fa"):
            draw_aligned_line(risk["clearance_warning_fa"], font_bold, 9, ring_color)
    else:
        draw_aligned_line(f"Deal Title: {case_payload['title']}", font_bold, 10)
        draw_aligned_line(f"Counterparty: {case_payload['counterparty']}   |   Commodity: {case_payload['commodity']}")
        draw_aligned_line(f"Incoterms: {case_payload.get('incoterms') or '—'}   |   Status: {st_en}")
        if risk.get("clearance_warning_en"):
            draw_aligned_line(risk["clearance_warning_en"], font_bold, 9, ring_color)

    y -= 8

    # Section 2: Cross-Document Comparison Matrix
    draw_section_heading("۲. جدول تطبیق بین‌اسنادی", "2. Cross-Document Consistency Matrix")

    doc_cols: list[str] = comparison_payload.get("document_columns") or ["invoice", "packing_list", "bill_of_lading"]
    rows: list[dict[str, Any]] = comparison_payload.get("rows") or []

    table_left = 34.0
    table_width = width - 68.0
    n_cols = len(doc_cols) + 2  # Field + docs + Status
    col_w = table_width / n_cols

    # Header row
    check_page_break(40)
    c.saveState()
    c.setFillColor(C_LAPIS)
    c.rect(table_left, y - 20, table_width, 22, fill=1, stroke=0)
    c.setStrokeColor(C_GOLD)
    c.line(table_left, y - 20, table_left + table_width, y - 20)
    c.setFillColor(colors.white)
    c.setFont(font_bold, 8.2)

    doc_short = {
        "invoice": ("فاکتور", "Invoice"),
        "packing_list": ("عدل‌بندی", "Packing List"),
        "bill_of_lading": ("بارنامه", "B/L"),
        "contract": ("قرارداد", "Contract"),
        "permit": ("مجوز", "Permit"),
    }
    headers = (
        [("وضعیت", "Status")] + [doc_short.get(d, (d, d)) for d in reversed(doc_cols)] + [("فیلد", "Field")]
        if lang == "fa"
        else [("Field", "Field")] + [doc_short.get(d, (d, d)) for d in doc_cols] + [("Status", "Status")]
    )
    for idx, (h_fa, h_en) in enumerate(headers):
        cx = table_left + idx * col_w + col_w / 2.0
        c.drawCentredString(cx, y - 13, shape_rtl(h_fa if lang == "fa" else h_en, lang))
    c.restoreState()
    y -= 22

    for r_idx, row in enumerate(rows):
        check_page_break(22)
        bg = C_CREAM if r_idx % 2 == 1 else C_SURFACE
        c.saveState()
        c.setFillColor(bg)
        c.rect(table_left, y - 18, table_width, 18, fill=1, stroke=0)
        c.setStrokeColor(colors.HexColor("#E2D8C3"))
        c.setLineWidth(0.4)
        c.rect(table_left, y - 18, table_width, 18, fill=0, stroke=1)

        st = row.get("status")
        st_txt = "OK" if st == "matched" else ("X" if st == "mismatch" else "-")
        st_fa_txt = "مطابق" if st == "matched" else ("مغایرت" if st == "mismatch" else "تک‌سند")
        st_color = C_EMERALD if st == "matched" else (C_TERRACOTTA if st == "mismatch" else C_MUTED)

        cells_data = row.get("cells") or {}
        if lang == "fa":
            row_vals = (
                [(st_fa_txt, st_color, font_bold)]
                + [
                    ((cells_data.get(d) or {}).get("value", "—")[:18], C_TERRACOTTA if (cells_data.get(d) or {}).get("cell_status") == "mismatch" else C_INK, font_reg)
                    for d in reversed(doc_cols)
                ]
                + [(row["label_fa"][:20], C_INK, font_bold)]
            )
        else:
            row_vals = (
                [(row["label_en"][:20], C_INK, font_bold)]
                + [
                    ((cells_data.get(d) or {}).get("value", "—")[:18], C_TERRACOTTA if (cells_data.get(d) or {}).get("cell_status") == "mismatch" else C_INK, font_reg)
                    for d in doc_cols
                ]
                + [(st_txt, st_color, font_bold)]
            )

        for idx, (val_str, col_c, fnt) in enumerate(row_vals):
            cx = table_left + idx * col_w + col_w / 2.0
            c.setFont(fnt, 7.6)
            c.setFillColor(col_c)
            c.drawCentredString(cx, y - 12, shape_rtl(str(val_str), lang))
        c.restoreState()
        y -= 18

    y -= 10

    # Section 3: Discrepancies & Root Causes
    draw_section_heading("۳. مغایرت‌ها و ریشه‌یابی هوشمند", "3. Discrepancies & Root Cause Diagnostics")
    discs = case_payload.get("discrepancies") or []
    if not discs:
        draw_aligned_line(
            "هیچ مغایرت بین‌اسنادی در این پرونده یافت نشد." if lang == "fa" else "No cross-document discrepancies detected.",
            font_reg,
            9.2,
            C_EMERALD,
        )
    else:
        for idx, d in enumerate(discs, start=1):
            t = d["title_fa"] if lang == "fa" else d["title_en"]
            desc = d["description_fa"] if lang == "fa" else d["description_en"]
            rc = d["root_cause_fa"] if lang == "fa" else d["root_cause_en"]
            draw_aligned_line(f"{idx}. {t} (+{d['risk_points']})", font_bold, 9.3, C_TERRACOTTA)
            draw_aligned_line(desc, font_reg, 8.6, C_INK, indent=52)
            draw_aligned_line(rc, font_reg, 8.4, C_MUTED, indent=52)
            y -= 4

    # Section 4: Smart Deadline Timeline
    draw_section_heading("۴. جدول زمانی و مهلت‌های کلیدی (Timeline)", "4. Smart Trade Deadline Timeline")
    for dl in case_payload.get("deadlines") or []:
        title = dl["title_fa"] if lang == "fa" else dl["title_en"]
        d_str = format_date_localized(
            datetime.fromisoformat(dl["due_date"]) if isinstance(dl["due_date"], str) else dl["due_date"],
            lang,
        )
        dl_status = dl["status"]
        col = C_EMERALD if dl_status == "completed" else (C_TERRACOTTA if dl_status in ("has_issue", "approaching") else C_INK)
        line_txt = (
            f"• {title} — سررسید: {d_str} ({dl['days_remaining']} روز)"
            if lang == "fa"
            else f"• {title} — Due: {d_str} ({dl['days_remaining']}d)"
        )
        draw_aligned_line(line_txt, font_reg, 8.8, col)

    y -= 6

    # Section 5: Prioritized Corrective Actions
    draw_section_heading("۵. اقدامات اصلاحی پیشنهادی (بر اساس بیشترین کاهش ریسک)", "5. Prioritized Corrective Actions")
    actions = case_payload.get("actions") or []
    if not actions:
        draw_aligned_line(
            "اقدام اصلاحی باز وجود ندارد؛ پرونده آماده ارسال نهایی است."
            if lang == "fa"
            else "No open corrective actions; case is ready for submission.",
            font_reg,
            9.0,
            C_EMERALD,
        )
    else:
        for act in actions:
            t = act["title_fa"] if lang == "fa" else act["title_en"]
            desc = act["description_fa"] if lang == "fa" else act["description_en"]
            draw_aligned_line(f"[{act['priority_rank']}] {t} (-{act['risk_reduction']})", font_bold, 9.2, C_TURQUOISE)
            draw_aligned_line(desc, font_reg, 8.5, C_INK, indent=52)

    c.save()
    return buf.getvalue()


def generate_commercial_trade_pdf(
    doc_heading: str,
    subtitle: str,
    fields_list: list[tuple[str, str]],
    footer_note: str = "ZAGROUS BARAZESH Petrochemical Trade Document Specimen",
) -> bytes:
    """Generates clean, authentic commercial PDFs (Invoice, Packing List, B/L, Contract, Permit)
    whose text and field coordinates are genuinely parsed by `pdfplumber` in ExtractionEngine!
    """
    buf = io.BytesIO()
    width, height = A4
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(doc_heading)

    # Header bar
    c.setFillColor(C_LAPIS)
    c.rect(36, height - 96, width - 72, 60, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(52, height - 62, doc_heading)
    c.setFont("Helvetica", 10)
    c.setFillColor(C_CREAM)
    c.drawString(52, height - 80, subtitle)

    y = height - 135
    c.setStrokeColor(C_GOLD)
    c.setLineWidth(1.0)
    c.line(36, y + 14, width - 36, y + 14)

    for idx, (label, val) in enumerate(fields_list):
        if idx % 2 == 0:
            c.setFillColor(colors.HexColor("#F8F5EC"))
            c.rect(36, y - 8, width - 72, 24, fill=1, stroke=0)
        c.setFillColor(C_INK)
        c.setFont("Helvetica-Bold", 10.5)
        # Keep label: value on a single horizontal baseline so word grouping extracts crisp line & bbox!
        c.drawString(48, y, f"{label}: {val}")
        y -= 28

    c.setStrokeColor(C_TURQUOISE)
    c.line(36, 70, width - 36, 70)
    c.setFont("Helvetica", 8.5)
    c.setFillColor(C_MUTED)
    c.drawString(48, 52, footer_note)
    c.save()
    return buf.getvalue()
