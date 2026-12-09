from __future__ import annotations

from difflib import SequenceMatcher
import io
import re
from typing import Any


def _to_float(val: Any) -> float | None:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).replace(",", "").strip()
    m = re.search(r"[-+]?\d*\.?\d+", s)
    if not m:
        return None
    try:
        return float(m.group(0))
    except ValueError:
        return None


def _parse_weight_kg(val: Any) -> float | None:
    if val is None:
        return None
    s = str(val).lower().replace(",", "").strip()
    num = _to_float(s)
    if num is None:
        return None
    if "mt" in s or "ton" in s:
        return round(num * 1000.0, 3)
    return round(num, 3)


def _normalize_text(s: str) -> str:
    return re.sub(r"[^a-z0-9\u0600-\u06ff]+", " ", (s or "").lower()).strip()


def normalize_mark_key(mark: str | None) -> str:
    """Normalizes Mark No.: uppercase, no spaces/hyphens, strip leading zeros ('XTR 06' == 'XTR6' == 'XTR 6')."""
    if not mark:
        return ""
    s = re.sub(r"[^A-Z0-9]", "", str(mark).upper())
    s = re.sub(r"^(?:X1R|XIR|XTRC)", "XTR", s)
    s = re.sub(r"^(?:DTP|OEP)", "DEP", s)
    m = re.match(r"^([A-Z]+)0*(\d+)$", s)
    if m:
        return f"{m.group(1)}{m.group(2)}"
    return s


def _text_similarity(a: str, b: str) -> float:
    na = _normalize_text(a)
    nb = _normalize_text(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    return SequenceMatcher(None, na, nb).ratio()


def _extract_tables_from_pdf_bytes(pdf_bytes: bytes) -> list[dict[str, Any]]:
    """Extracts structured line items from PDF tables using pdfplumber."""
    items: list[dict[str, Any]] = []
    try:
        import pdfplumber
    except ImportError:
        return items

    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            row_idx = 1
            for page in pdf.pages:
                tables = page.extract_tables() or []
                for tbl in tables:
                    if not tbl or len(tbl) < 2:
                        continue
                    headers = [str(c or "").strip().lower() for c in tbl[0]]
                    for r in tbl[1:]:
                        cells = [str(c or "").strip() for c in r]
                        if not any(cells):
                            continue
                        joined = " ".join(cells)
                        if len(joined) < 3:
                            continue

                        # Map columns heuristically
                        name = ""
                        hs = ""
                        qty = None
                        unit = "UNIT"
                        gross = None

                        for h, val in zip(headers, cells):
                            if not val:
                                continue
                            if any(k in h for k in ("desc", "item", "commodity", "goods", "product", "کالا", "شرح")):
                                name = val
                            elif any(k in h for k in ("hs", "tariff", "تعرفه", "کد")):
                                hs = val
                            elif any(k in h for k in ("gross", "weight", "وزن")):
                                gross = _parse_weight_kg(val)
                            elif any(k in h for k in ("qty", "quantity", "تعداد", "مقدار")):
                                qty = _to_float(val)
                            elif any(k in h for k in ("unit", "واحد")):
                                unit = val.upper()

                        if not name:
                            # Pick longest non-numeric cell as description
                            text_cells = [c for c in cells if c and not re.fullmatch(r"[\d.,\s/%-]+", c)]
                            if text_cells:
                                name = max(text_cells, key=len)

                        if not hs:
                            hs_m = re.search(r"\b(\d{4}\.\d{2}(?:\.\d{2})?)\b", joined)
                            if hs_m:
                                hs = hs_m.group(1)

                        if name:
                            items.append(
                                {
                                    "row_number": row_idx,
                                    "item_name": name,
                                    "hs_code": hs,
                                    "quantity": qty,
                                    "unit": unit,
                                    "gross_weight_kg": gross,
                                    "net_weight_kg": None,
                                    "unit_price": None,
                                    "total_price": None,
                                    "package_info": "",
                                }
                            )
                            row_idx += 1
    except Exception:
        return items

    return items


def extract_line_items_from_document(
    raw_text: str | None,
    extracted_fields: list[dict[str, Any]] | None = None,
    pdf_bytes: bytes | None = None,
) -> list[dict[str, Any]]:
    """
    RAG-style structured line-item extractor for Packing List & Commercial Invoice.
    1. Extracts real tables from PDF bytes if provided.
    2. Scans raw_text for multi-row tabular items.
    3. Falls back to ExtractedFields ONLY if a real `commodity` / `product` / `description` exists
       (never fabricates a dummy 'Trade Commodity' row).
    """
    if pdf_bytes:
        tbl_items = _extract_tables_from_pdf_bytes(pdf_bytes)
        if tbl_items:
            return tbl_items

    items: list[dict[str, Any]] = []
    text = raw_text or ""

    # Pattern 1b: ONLY PACKING LIST No / CONTAINER N. (xxxx0700863 / MAFI ...) — no XTR/DEP rows
    pl_no_pattern = re.compile(r"\b(x{2,4}\s*\d{5,8}|MAF[I1l][\s_-]*[A-Za-z0-9_-]+)", re.I)
    if pl_no_pattern.search(text):
        current_parent_row = 0
        current_page = 1
        for line in text.splitlines():
            pm = re.match(r"^__PAGE_(\d+)__$", line.strip())
            if pm:
                current_page = int(pm.group(1))
                continue
            pl_nos = pl_no_pattern.findall(line)
            if not pl_nos:
                continue
            row_m = re.match(r"^\s*(\d{1,3})\b", line)
            if row_m:
                current_parent_row = int(row_m.group(1))
            pl_no_val = pl_nos[0].strip()
            row_words = len(line.split())
            nums = [
                _to_float(n)
                for n in re.findall(r"\b(\d{1,3}(?:,\d{3})+|\d{3,6})\b", line)
            ]
            nums = [n for n in nums if n is not None and 50 <= n <= 500000]
            contract_kg = nums[0] if nums else None
            delivered_kg = nums[1] if len(nums) > 1 else None
            key = normalize_mark_key(pl_no_val)
            conf = 98 if re.match(r"^(xxxx|MAFI)", pl_no_val, re.I) else 20
            items.append(
                {
                    "row_number": len(items) + 1,
                    "parent_row": current_parent_row or (len(items) + 1),
                    "part_no": "",
                    "packing_list_no": pl_no_val,
                    "container_no": pl_no_val,
                    "mark_no": key,
                    "item_name": key,
                    "hs_code": key,
                    "quantity": 1,
                    "unit": "PACK",
                    "net_weight_kg": delivered_kg or contract_kg,
                    "gross_weight_kg": contract_kg,
                    "delivered_weight_kg": delivered_kg,
                    "unit_price": None,
                    "total_price": None,
                    "package_info": key,
                    "page_count": current_page,
                    "word_count": row_words,
                    "ocr_confidence": conf,
                }
            )
        if items:
            max_rno = max((int(it.get("parent_row") or 0) for it in items), default=0)
            if max_rno >= 20 and len(items) > 30:
                from .reconciliation_engine import ensure_row_sequence_completeness
                for it in items:
                    it["row_number"] = it.get("parent_row") or it.get("row_number")
                comp = ensure_row_sequence_completeness(items, expected_max=max(82, max_rno))
                return comp["rows"]
            return items

    # Pattern 1: Pipe, tab, or multi-space delimited rows starting with row number
    row_pattern = re.compile(
        r"^\s*(\d{1,3})\s*(?:[|\t,;]+|\s{2,})\s*([^\n]{3,120})$",
        re.MULTILINE,
    )
    for m in row_pattern.finditer(text):
        row_no = int(m.group(1))
        rest = m.group(2).strip()
        # Split by pipe/tab/double-space
        parts = [p.strip() for p in re.split(r"[|\t;]+|\s{2,}", rest) if p.strip()]
        if not parts:
            continue
        name = parts[0]
        if re.fullmatch(r"[\d.,/%-]+", name):
            continue
        hs_m = re.search(r"\b(\d{4}\.\d{2}(?:\.\d{2})?)\b", rest)
        qty_m = re.search(r"(\d[\d,]*\.?\d*)\s*(mt|ton|kg|pcs|carton|bag|drum|bbl)\b", rest, re.I)
        items.append(
            {
                "row_number": row_no,
                "item_name": name,
                "hs_code": hs_m.group(1) if hs_m else "",
                "quantity": _to_float(qty_m.group(1)) if qty_m else None,
                "unit": qty_m.group(2).upper() if qty_m else "UNIT",
                "gross_weight_kg": _parse_weight_kg(qty_m.group(0))
                if qty_m and qty_m.group(2).lower() in ("kg", "mt", "ton")
                else None,
                "net_weight_kg": None,
                "unit_price": None,
                "total_price": None,
                "package_info": "",
            }
        )

    if items:
        return items

    # Pattern 2: Synthesize from ExtractedFields ONLY if real commodity exists
    fmap: dict[str, str] = {}
    for f in extracted_fields or []:
        k = str(f.get("field_key") or "").strip().lower()
        v = str(f.get("field_value") or "").strip()
        if k and v:
            fmap[k] = v

    commodity = fmap.get("commodity") or fmap.get("product") or fmap.get("description")
    if commodity and commodity.lower() != "trade commodity":
        hs_code = fmap.get("hs_code") or fmap.get("hs") or ""
        qty_raw = fmap.get("quantity") or fmap.get("qty") or ""
        qty_num = _to_float(qty_raw)
        unit = "MT" if "mt" in qty_raw.lower() else ("KG" if "kg" in qty_raw.lower() else "UNIT")
        gross_kg = _parse_weight_kg(fmap.get("gross_weight") or fmap.get("weight") or qty_raw)
        net_kg = _parse_weight_kg(fmap.get("net_weight"))
        total_val = _to_float(fmap.get("total_value") or fmap.get("amount"))
        items.append(
            {
                "row_number": 1,
                "item_name": commodity,
                "hs_code": hs_code,
                "quantity": qty_num,
                "unit": unit,
                "gross_weight_kg": gross_kg,
                "net_weight_kg": net_kg,
                "unit_price": round(total_val / qty_num, 2) if (total_val and qty_num) else None,
                "total_price": total_val,
                "package_info": fmap.get("incoterms") or "",
            }
        )

    return items


def compare_invoice_with_packing_list(
    packing_list_items: list[dict[str, Any]],
    invoice_items: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Compares every item in Commercial Invoice against Packing List items.
    Ignores blank rows; requires at least 1 valid item in both lists.
    """
    clean_pl = [r for r in packing_list_items if str(r.get("item_name") or "").strip()]
    clean_inv = [r for r in invoice_items if str(r.get("item_name") or "").strip()]

    if not clean_inv:
        return {
            "error": True,
            "message_fa": "استخراج فاکتور ناموفق بود",
            "message_en": "Invoice extraction failed",
            "total_invoice_items": 0,
            "total_packing_list_items": len(clean_pl),
            "matched_count": 0,
            "discrepancy_count": 0,
            "missing_from_invoice_count": len(clean_pl),
            "overall_error_probability": 100.0,
            "invoice_items_report": [],
            "missing_from_invoice": [],
            "matched_with_discrepancies": [],
            "in_invoice_not_in_pl": [],
            "in_pl_not_in_invoice": [],
        }

    matched_pl_indices: set[int] = set()
    invoice_report: list[dict[str, Any]] = []

    for idx, inv in enumerate(clean_inv):
        inv_name = str(inv.get("item_name") or "").strip()
        inv_mark = normalize_mark_key(inv.get("mark_no") or inv.get("hs_code") or inv_name.split("—")[0])
        inv_hs = str(inv.get("hs_code") or "").strip()
        inv_qty = _to_float(inv.get("quantity"))
        inv_gross = _to_float(inv.get("gross_weight_kg"))

        best_pl_idx = -1
        best_score = 0.0
        is_mark_code = bool(re.match(r"^(?:XTR|DEP)\d+$", inv_mark))

        for p_idx, pl in enumerate(clean_pl):
            pl_name = str(pl.get("item_name") or "").strip()
            pl_mark = normalize_mark_key(pl.get("mark_no") or pl.get("hs_code") or pl_name.split("—")[0])
            if inv_mark and pl_mark and inv_mark == pl_mark:
                best_pl_idx = p_idx
                best_score = 1.0
                break
            if is_mark_code:
                continue
            pl_hs = str(pl.get("hs_code") or "").strip()
            name_sim = _text_similarity(inv_name, pl_name)
            hs_bonus = 0.25 if (inv_hs and pl_hs and inv_hs == pl_hs) else 0.0
            score = min(1.0, name_sim + hs_bonus)
            if score > best_score:
                best_score = score
                best_pl_idx = p_idx

        if best_pl_idx == -1 or best_score < 0.35:
            invoice_report.append(
                {
                    "invoice_row": inv.get("row_number", idx + 1),
                    "invoice_item_name": inv_name,
                    "invoice_hs_code": inv_hs,
                    "invoice_quantity": inv_qty,
                    "invoice_gross_weight_kg": inv_gross,
                    "matched_pl_row": None,
                    "matched_pl_item_name": None,
                    "status": "not_in_packing_list",
                    "error_probability": 100.0,
                    "discrepancy_fa": "این کالا در Packing List یافت نشد!",
                    "discrepancy_en": "Item not found in Packing List!",
                }
            )
            continue

        matched_pl_indices.add(best_pl_idx)
        pl = clean_pl[best_pl_idx]
        pl_name = str(pl.get("item_name") or "").strip()
        pl_hs = str(pl.get("hs_code") or "").strip()
        pl_qty = _to_float(pl.get("quantity"))
        pl_gross = _to_float(pl.get("gross_weight_kg"))

        issues_fa: list[str] = []
        issues_en: list[str] = []
        error_prob = 0.0

        name_sim = _text_similarity(inv_name, pl_name)
        if name_sim < 0.90:
            name_err = round((1.0 - name_sim) * 45.0, 1)
            error_prob += name_err
            issues_fa.append(f"تفاوت در شرح کالا (شباهت {round(name_sim * 100)}٪)")
            issues_en.append(f"Description variance ({round(name_sim * 100)}% similarity)")

        if inv_hs and pl_hs and inv_hs != pl_hs:
            error_prob += 35.0
            issues_fa.append(f"مغایرت کد تعرفه: فاکتور ({inv_hs}) ≠ Packing List ({pl_hs})")
            issues_en.append(f"HS Code mismatch: Invoice ({inv_hs}) ≠ PL ({pl_hs})")

        if inv_gross is not None and pl_gross is not None and max(inv_gross, pl_gross) > 0:
            w_diff_pct = abs(inv_gross - pl_gross) / max(inv_gross, pl_gross) * 100.0
            if w_diff_pct > 0.1:
                w_err = min(60.0, round(w_diff_pct * 5.0 + 15.0, 1))
                error_prob += w_err
                issues_fa.append(
                    f"اختلاف وزن ناخالص: فاکتور {inv_gross:,.0f} kg در برابر Packing List {pl_gross:,.0f} kg ({w_diff_pct:.1f}٪)"
                )
                issues_en.append(
                    f"Gross weight mismatch: Invoice {inv_gross:,.0f} kg vs PL {pl_gross:,.0f} kg ({w_diff_pct:.1f}%)"
                )

        if inv_qty is not None and pl_qty is not None and max(inv_qty, pl_qty) > 0:
            q_diff_pct = abs(inv_qty - pl_qty) / max(inv_qty, pl_qty) * 100.0
            if q_diff_pct > 0.1:
                q_err = min(60.0, round(q_diff_pct * 5.0 + 15.0, 1))
                error_prob += q_err
                issues_fa.append(f"اختلاف تعداد: فاکتور {inv_qty} در برابر Packing List {pl_qty}")
                issues_en.append(f"Quantity mismatch: Invoice {inv_qty} vs PL {pl_qty}")

        error_prob = min(100.0, round(error_prob, 1))
        status = "exact_match" if error_prob == 0.0 else "discrepancy"

        invoice_report.append(
            {
                "invoice_row": inv.get("row_number", idx + 1),
                "invoice_item_name": inv_name,
                "invoice_hs_code": inv_hs,
                "invoice_quantity": inv_qty,
                "invoice_gross_weight_kg": inv_gross,
                "matched_pl_row": pl.get("row_number", best_pl_idx + 1),
                "matched_pl_item_name": pl_name,
                "status": status,
                "error_probability": error_prob,
                "discrepancy_fa": " | ".join(issues_fa) if issues_fa else "تطابق کامل با Packing List",
                "discrepancy_en": " | ".join(issues_en) if issues_en else "Exact match with Packing List",
            }
        )

    missing_from_invoice: list[dict[str, Any]] = []
    for p_idx, pl in enumerate(clean_pl):
        if p_idx not in matched_pl_indices:
            missing_from_invoice.append(
                {
                    "pl_row": pl.get("row_number", p_idx + 1),
                    "item_name": pl.get("item_name"),
                    "hs_code": pl.get("hs_code"),
                    "quantity": pl.get("quantity"),
                    "unit": pl.get("unit"),
                    "gross_weight_kg": pl.get("gross_weight_kg"),
                    "message_fa": f"ردیف {pl.get('row_number', p_idx + 1)} ({pl.get('item_name')}) در Packing List وجود دارد اما در فاکتور خرید یافت نشد.",
                    "message_en": f"Row {pl.get('row_number', p_idx + 1)} ({pl.get('item_name')}) exists in Packing List but is missing from Commercial Invoice.",
                }
            )

    discrepancy_count = sum(1 for r in invoice_report if r["status"] != "exact_match")
    avg_err = (
        round(sum(r["error_probability"] for r in invoice_report) / len(invoice_report), 1)
        if invoice_report
        else 0.0
    )

    matched_with_discrepancies = [r for r in invoice_report if r["status"] == "discrepancy"]
    in_invoice_not_in_pl = [r for r in invoice_report if r["status"] == "not_in_packing_list"]
    in_pl_not_in_invoice = missing_from_invoice

    return {
        "error": False,
        "total_invoice_items": len(clean_inv),
        "total_packing_list_items": len(clean_pl),
        "matched_count": len(clean_inv) - discrepancy_count,
        "discrepancy_count": discrepancy_count,
        "missing_from_invoice_count": len(missing_from_invoice),
        "overall_error_probability": avg_err,
        "invoice_items_report": invoice_report,
        "missing_from_invoice": missing_from_invoice,
        "matched_with_discrepancies": matched_with_discrepancies,
        "in_invoice_not_in_pl": in_invoice_not_in_pl,
        "in_pl_not_in_invoice": in_pl_not_in_invoice,
    }
