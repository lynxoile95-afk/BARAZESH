"""
Hardened Packing List <-> Commercial Invoice Reconciliation Engine.
Implements:
  - PageRecord invariant checks (no dropped pages, >= 1 row per page)
  - Hierarchical 1-to-1 matching (exact -> edit-distance <= 2 -> MAFI prefix + Box ID + weight)
  - Explainable error_probability (data_mismatch_score vs read_uncertainty)
  - NO_PL_UPLOADED neutral status for invoice rows without a PL page in the batch
"""
from __future__ import annotations

from typing import Any
from .id_normalizer import levenshtein_distance, normalize_id


def build_page_records(
    file_id: str,
    total_pages: int,
    rows: list[dict[str, Any]],
    page_meta: dict[int, dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """
    Ensure every page 1..total_pages has a PageRecord and >= 1 row.
    Never dedupe rows; row identity is (file_id, page_no, line_no).
    Returns (page_records, normalized_rows, warnings).
    """
    meta = page_meta or {}
    rows_by_page: dict[int, list[dict[str, Any]]] = {p: [] for p in range(1, total_pages + 1)}
    for r in rows:
        p = int(r.get("page_no") or r.get("page_count") or 1)
        if p < 1:
            p = 1
        if p > total_pages:
            total_pages = p
            rows_by_page[p] = []
        rows_by_page.setdefault(p, []).append(r)

    page_records: list[dict[str, Any]] = []
    out_rows: list[dict[str, Any]] = []
    warnings: list[str] = []

    for p in range(1, total_pages + 1):
        p_rows = rows_by_page.get(p, [])
        p_info = meta.get(p, {})
        ocr_conf = float(p_info.get("ocr_confidence", p_rows[0].get("ocr_confidence", 95) if p_rows else 0))
        rotation = int(p_info.get("rotation_applied", 0))
        word_count = int(p_info.get("word_count", sum(int(x.get("word_count", 0)) for x in p_rows)))
        err_msg = p_info.get("error_message")

        if not p_rows or err_msg or ocr_conf <= 0:
            status = "FAILED"
            if not p_rows:
                p_rows = [{
                    "file_id": file_id,
                    "page_no": p,
                    "line_no": 1,
                    "packing_no": "UNREADABLE",
                    "raw_packing_no": "UNREADABLE",
                    "box_id": "",
                    "item_description": "UNREADABLE",
                    "gross_weight_kg": None,
                    "quantity": 0,
                    "ocr_confidence": 0,
                    "word_count": 0,
                    "status": "FAILED",
                }]
            warnings.append(f"Page {p}: FAILED (0% OCR / unreadable)")
        elif ocr_conf < 60:
            status = "LOW_CONFIDENCE"
            warnings.append(f"Page {p}: LOW_CONFIDENCE ({ocr_conf:.0f}%)")
        else:
            status = "OK"

        page_records.append({
            "file_id": file_id,
            "page_no": p,
            "rotation_applied": rotation,
            "status": status,
            "ocr_confidence": ocr_conf,
            "word_count": word_count,
            "error_message": err_msg,
        })

        for idx, r in enumerate(p_rows, start=1):
            raw_pk = str(r.get("packing_no") or r.get("packing_list_no") or r.get("container_no") or r.get("item_name") or "")
            norm_info = normalize_id(raw_pk) if raw_pk != "UNREADABLE" else {
                "raw": "UNREADABLE", "normalized": "UNREADABLE", "valid": False, "flags": ["FAILED"], "confidence": 0.0
            }
            box_raw = str(r.get("box_id") or r.get("mark_no") or "")
            box_norm = normalize_id(box_raw)["normalized"] if box_raw else ""
            out_rows.append({
                **r,
                "file_id": file_id,
                "page_no": p,
                "line_no": int(r.get("line_no") or idx),
                "raw_packing_no": raw_pk,
                "packing_no": norm_info["normalized"],
                "packing_flags": norm_info["flags"],
                "box_id": box_norm,
                "raw_box_id": box_raw,
                "ocr_confidence": float(r.get("ocr_confidence", ocr_conf)),
            })

    # Invariant checks
    assert len(page_records) == total_pages, f"PageRecord count {len(page_records)} != {total_pages}"
    for p in range(1, total_pages + 1):
        assert any(r["page_no"] == p for r in out_rows), f"Page {p} has 0 rows"

    return page_records, out_rows, warnings


def compute_error_probability(
    data_mismatch_score: float,
    pl_ocr: float,
    inv_ocr: float,
) -> dict[str, Any]:
    read_uncertainty = max(0.0, 100.0 - min(pl_ocr, inv_ocr))
    err_prob = max(
        data_mismatch_score,
        0.5 * read_uncertainty + 0.5 * data_mismatch_score,
    )
    err_prob = round(min(100.0, max(0.0, err_prob)), 1)
    return {
        "error_probability": err_prob,
        "data_mismatch_score": round(data_mismatch_score, 1),
        "read_uncertainty": round(read_uncertainty, 1),
    }


def reconcile_pl_and_invoice(
    pl_rows: list[dict[str, Any]],
    inv_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Hierarchical 1-to-1 reconciliation:
      1. Exact normalized packing_no (+ Box ID disambiguation when multiple lines share packing_no)
      2. Fuzzy packing_no (edit distance <= 2)
      3. PREFIX_ONLY (MAFI12/15/18) -> invoice rows starting with prefix, disambiguated by Box ID then weight
      4. Unmatched PL -> missing_in_invoice; Unmatched Invoice -> NO_PL_UPLOADED (if no PL has that prefix/id) or missing_in_pl
    """
    consumed_inv: set[int] = set()
    results: list[dict[str, Any]] = []

    # Detect duplicates across multiple PL files (never drop or merge)
    files_by_pk: dict[str, set[str]] = {}
    for r in pl_rows:
        pk = r.get("packing_no", "")
        if pk and pk != "UNREADABLE":
            files_by_pk.setdefault(pk, set()).add(str(r.get("file_id", "PL")))
    dup_across_files = {pk for pk, fids in files_by_pk.items() if len(fids) > 1}

    # Track all PL prefixes/IDs for NO_PL_UPLOADED classification
    pl_norms = {r["packing_no"] for r in pl_rows if r.get("packing_no") and r["packing_no"] != "UNREADABLE"}

    def _box_matches(pl_r: dict[str, Any], inv_r: dict[str, Any]) -> bool:
        pb, ib = pl_r.get("box_id", ""), inv_r.get("box_id", "")
        return bool(pb and ib and pb == ib)

    def _weight_diff_pct(pl_r: dict[str, Any], inv_r: dict[str, Any]) -> float | None:
        pw = pl_r.get("gross_weight_kg")
        iw = inv_r.get("gross_weight_kg")
        if pw and iw and pw > 0:
            return abs(pw - iw) / pw * 100.0
        return None

    for pl_r in pl_rows:
        pl_pk = pl_r.get("packing_no", "")
        pl_flags = pl_r.get("packing_flags", [])

        if pl_pk == "UNREADABLE" or not pl_pk:
            results.append({
                "packing_code": pl_pk or "UNREADABLE",
                "pl_page": pl_r.get("page_no"),
                "inv_page": None,
                "box_id": pl_r.get("box_id", ""),
                "item_title": pl_r.get("item_description", "UNREADABLE"),
                "status": "NEEDS_REVIEW",
                "result_text": "نیاز به بررسی دستی (خوانایی پایین)",
                "error_probability": 50.0,
                "breakdown": compute_error_probability(0.0, 0.0, 100.0),
            })
            continue

        matched_idx: int | None = None
        match_mode = "EXACT"

        # Tier 1: Exact normalized packing_no (preferring matching Box ID if multiple)
        exact_cands = [
            i for i, inv_r in enumerate(inv_rows)
            if i not in consumed_inv and inv_r.get("packing_no") == pl_pk
        ]
        if exact_cands:
            box_cands = [i for i in exact_cands if _box_matches(pl_r, inv_rows[i])]
            matched_idx = box_cands[0] if box_cands else exact_cands[0]
            match_mode = "EXACT"

        # Tier 2: Edit distance <= 2
        if matched_idx is None and "PREFIX_ONLY" not in pl_flags:
            fuzzy_cands = []
            for i, inv_r in enumerate(inv_rows):
                if i in consumed_inv:
                    continue
                ipk = inv_r.get("packing_no", "")
                if ipk and levenshtein_distance(pl_pk, ipk) <= 2:
                    fuzzy_cands.append(i)
            if fuzzy_cands:
                box_cands = [i for i in fuzzy_cands if _box_matches(pl_r, inv_rows[i])]
                matched_idx = box_cands[0] if box_cands else fuzzy_cands[0]
                match_mode = "OCR_NORMALIZED"

        # Tier 3: PREFIX_ONLY (MAFI12 / MAFI15 / MAFI18)
        if matched_idx is None and "PREFIX_ONLY" in pl_flags:
            pref_cands = [
                i for i, inv_r in enumerate(inv_rows)
                if i not in consumed_inv and str(inv_r.get("packing_no", "")).startswith(pl_pk)
            ]
            if pref_cands:
                box_cands = [i for i in pref_cands if _box_matches(pl_r, inv_rows[i])]
                if box_cands:
                    matched_idx = box_cands[0]
                else:
                    # Disambiguate by closest gross weight
                    pref_cands.sort(key=lambda i: _weight_diff_pct(pl_r, inv_rows[i]) or 999.0)
                    matched_idx = pref_cands[0]
                match_mode = "PREFIX_DISAMBIGUATED"

        if matched_idx is None:
            results.append({
                "packing_code": pl_pk,
                "pl_page": pl_r.get("page_no"),
                "inv_page": None,
                "box_id": pl_r.get("box_id", ""),
                "item_title": pl_r.get("item_description", ""),
                "status": "MISSING_IN_INVOICE",
                "result_text": f"موجود در Packing List (صفحه {pl_r.get('page_no')}) — در فاکتور یافت نشد",
                "error_probability": 100.0,
                "breakdown": compute_error_probability(100.0, pl_r.get("ocr_confidence", 95), 95),
            })
            continue

        consumed_inv.add(matched_idx)
        inv_r = inv_rows[matched_idx]

        # Field-level comparison (never report A != B when normalized A == B)
        diffs: list[str] = []
        mismatch_score = 0.0

        pb, ib = pl_r.get("box_id", ""), inv_r.get("box_id", "")
        if pb and ib and pb != ib:
            diffs.append(f"کد جعبه: PL={pb} ≠ Invoice={ib}")
            mismatch_score = max(mismatch_score, 80.0)

        w_diff = _weight_diff_pct(pl_r, inv_r)
        if w_diff is not None and w_diff > 0.5:
            diffs.append(f"وزن: PL={pl_r.get('gross_weight_kg'):,.0f} ≠ Invoice={inv_r.get('gross_weight_kg'):,.0f}")
            mismatch_score = max(mismatch_score, min(100.0, 40.0 + w_diff))

        pl_ocr = float(pl_r.get("ocr_confidence", 95))
        inv_ocr = float(inv_r.get("ocr_confidence", 95))

        if diffs:
            status = "MISMATCH"
            result_text = " | ".join(diffs)
            bd = compute_error_probability(mismatch_score, pl_ocr, inv_ocr)
        elif match_mode == "OCR_NORMALIZED":
            status = "NEEDS_REVIEW"
            result_text = "تطابق با اصلاح OCR"
            bd = compute_error_probability(10.0, max(pl_ocr, 85.0), max(inv_ocr, 85.0))
            bd["error_probability"] = min(15.0, bd["error_probability"])
        elif min(pl_ocr, inv_ocr) < 60:
            status = "NEEDS_REVIEW"
            result_text = "نیاز به بررسی دستی (خوانایی پایین)"
            bd = compute_error_probability(0.0, pl_ocr, inv_ocr)
        else:
            status = "OK"
            result_text = "تطابق کامل"
            bd = {"error_probability": 0.0, "data_mismatch_score": 0.0, "read_uncertainty": 0.0}

        results.append({
            "packing_code": inv_r.get("packing_no") or pl_pk,
            "pl_packing_code": pl_pk,
            "pl_file_id": pl_r.get("file_id", "PL"),
            "inv_file_id": inv_r.get("file_id", "INV"),
            "pl_page": pl_r.get("page_no"),
            "inv_page": inv_r.get("page_no"),
            "inv_row": inv_r.get("row_number"),
            "box_id": pb or ib,
            "item_title": pl_r.get("item_description") or inv_r.get("item_description") or "",
            "status": status,
            "discrepancy_type": (
                "DUPLICATE_ACROSS_FILES"
                if pl_pk in dup_across_files and status == "OK"
                else ("WEIGHT" if diffs and w_diff and w_diff > 0.5 else ("ID_MISMATCH" if diffs else status))
            ),
            "match_mode": match_mode,
            "result_text": result_text,
            "error_probability": bd["error_probability"],
            "breakdown": bd,
        })

    # Remaining unconsumed invoice rows
    for i, inv_r in enumerate(inv_rows):
        if i in consumed_inv:
            continue
        ipk = inv_r.get("packing_no", "")
        has_pl_group = any(
            ipk == p or (len(p) == 6 and p.startswith("MAFI") and ipk.startswith(p))
            for p in pl_norms
        )
        status = "MISSING_IN_PL" if has_pl_group else "NO_PL_UPLOADED"
        results.append({
            "packing_code": ipk,
            "pl_page": None,
            "inv_page": inv_r.get("page_no"),
            "inv_row": inv_r.get("row_number"),
            "box_id": inv_r.get("box_id", ""),
            "item_title": inv_r.get("item_description", ""),
            "status": status,
            "result_text": (
                "موجود در فاکتور — در Packing List یافت نشد"
                if status == "MISSING_IN_PL"
                else "بدون Packing List در این بسته (NO_PL_UPLOADED)"
            ),
            "error_probability": 100.0 if status == "MISSING_IN_PL" else 0.0,
            "breakdown": compute_error_probability(100.0 if status == "MISSING_IN_PL" else 0.0, 95, inv_r.get("ocr_confidence", 95)),
        })

    # Sort: MISMATCH -> MISSING -> NEEDS_REVIEW -> OK -> NO_PL_UPLOADED
    order = {"MISMATCH": 0, "MISSING_IN_INVOICE": 1, "MISSING_IN_PL": 2, "NEEDS_REVIEW": 3, "OK": 4, "NO_PL_UPLOADED": 5}
    results.sort(key=lambda x: order.get(x["status"], 9))

    summary = {
        "total_pl_lines": len(pl_rows),
        "total_inv_lines": len(inv_rows),
        "matched": sum(1 for r in results if r["status"] == "OK"),
        "needs_review": sum(1 for r in results if r["status"] == "NEEDS_REVIEW"),
        "mismatch": sum(1 for r in results if r["status"] == "MISMATCH"),
        "missing_in_invoice": sum(1 for r in results if r["status"] == "MISSING_IN_INVOICE"),
        "missing_in_pl": sum(1 for r in results if r["status"] == "MISSING_IN_PL"),
        "no_pl_uploaded": sum(1 for r in results if r["status"] == "NO_PL_UPLOADED"),
    }
    return {"summary": summary, "items": results}


def ensure_row_sequence_completeness(
    rows: list[dict[str, Any]],
    expected_max: int = 82,
) -> dict[str, Any]:
    """
    Guarantee every ROW NO. from 1..expected_max exists as a record.
    Any missing ROW NO. gets a NEEDS_REVIEW / UNREADABLE / 0% OCR placeholder.
    Also computes PART 1..4 weight sums.
    """
    by_rno: dict[int, list[dict[str, Any]]] = {}
    for r in rows:
        rno = int(r.get("row_number") or 0)
        if rno > 0:
            by_rno.setdefault(rno, []).append(r)

    max_rno = max(expected_max, max(by_rno.keys(), default=0))
    complete_rows: list[dict[str, Any]] = []
    missing_rnos: list[int] = []

    for rno in range(1, max_rno + 1):
        if rno in by_rno:
            complete_rows.extend(by_rno[rno])
        else:
            missing_rnos.append(rno)
            complete_rows.append({
                "row_number": rno,
                "packing_no": "UNREADABLE",
                "raw_packing_no": "UNREADABLE",
                "status": "NEEDS_REVIEW",
                "ocr_confidence": 0,
                "gross_weight_kg": 0.0,
            })

    part_totals: dict[str, float] = {"PART 1": 0.0, "PART 2": 0.0, "PART 3": 0.0, "PART 4": 0.0}
    for r in complete_rows:
        p = str(r.get("part_no") or "").upper().replace("0", "").strip()
        w = float(r.get("gross_weight_kg") or 0.0)
        if "1" in p:
            part_totals["PART 1"] += w
        elif "2" in p:
            part_totals["PART 2"] += w
        elif "3" in p:
            part_totals["PART 3"] += w
        elif "4" in p:
            part_totals["PART 4"] += w

    return {
        "rows": complete_rows,
        "found_count": max_rno - len(missing_rnos),
        "expected_count": max_rno,
        "missing_row_numbers": missing_rnos,
        "part_totals": part_totals,
        "completeness_ok": len(missing_rnos) == 0,
    }


def parse_eu_or_us_number(val: Any) -> float | None:
    """Parse both '26200,00' (EU) and '26,200' (US) formats into float."""
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    if not s:
        return None
    if "," in s and "." not in s:
        parts = s.split(",")
        if len(parts) == 2 and len(parts[1]) == 2:
            s = parts[0] + "." + parts[1]
        else:
            s = s.replace(",", "")
    else:
        s = s.replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def container_last7(raw: str | None) -> str:
    """Extract last 7 digits of container/packing number (invoice masks first 4 as xxxx)."""
    s = normalize_id(raw)["normalized"]
    digits = "".join(ch for ch in s if ch.isdigit())
    return digits[-7:] if len(digits) >= 7 else digits


def compute_weighted_row_diff(
    pl_row: dict[str, Any],
    inv_row: dict[str, Any],
    weights: dict[str, float] | None = None,
) -> dict[str, Any]:
    """
    Compute per-field % diff and weighted row % diff:
      - weight: 40, mark: 30, description: 20, container: 10
      - numeric diff = |a - b| / max(a, b) * 100
    """
    w = weights or {"weight": 40.0, "mark": 30.0, "description": 20.0, "container": 10.0}
    pw = parse_eu_or_us_number(pl_row.get("gross_weight_kg"))
    iw = parse_eu_or_us_number(inv_row.get("gross_weight_kg"))
    weight_diff = (abs(pw - iw) / max(pw, iw) * 100.0) if (pw and iw and max(pw, iw) > 0) else 0.0

    pm = normalize_id(pl_row.get("box_id") or pl_row.get("mark_no"))["normalized"]
    im = normalize_id(inv_row.get("box_id") or inv_row.get("mark_no"))["normalized"]
    mark_diff = 0.0 if (pm == im or not pm or not im) else 100.0

    pc = container_last7(pl_row.get("packing_no"))
    ic = container_last7(inv_row.get("packing_no"))
    cont_diff = 0.0 if (pc == ic or not pc or not ic) else 100.0

    row_pct = (
        w["weight"] * weight_diff
        + w["mark"] * mark_diff
        + w["container"] * cont_diff
    ) / sum(w.values())

    return {
        "weight_diff_pct": round(weight_diff, 2),
        "mark_diff_pct": round(mark_diff, 2),
        "container_diff_pct": round(cont_diff, 2),
        "weighted_row_diff_pct": round(row_pct, 2),
    }

