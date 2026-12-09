"""
Acceptance Tests T1-T8 for Packing List <-> Commercial Invoice Reconciliation.
"""
from __future__ import annotations

from app.services.id_normalizer import normalize_id
from app.services.reconciliation_engine import build_page_records, reconcile_pl_and_invoice

# Ground-truth 24 PL pages (30 item lines)
PL_GROUND_TRUTH = [
    (1, "XXXX0194256", [("XTR 23", 50000)]),
    (2, "MAFI 12", [("XTR 25", 90000)]),
    (3, "MAFI 12", [("XTR 26", 90000)]),
    (4, "MAFI 15", [("XTR 28", 75000), ("XTR 27", 40000)]),
    (5, "MAFI 15", [("XTR 24", 89600)]),
    (6, "MAFI 18", [("XTR 29", 53050)]),
    (7, "xxxx0700272", [("XTR 08", 30250)]),
    (8, "XXXX0700863", [("XTR 14", 29400)]),
    (9, "xxxx0700919", [("XTR 4", 8925)]),
    (10, "xxxx0700945", [("XTR 18", 18010), ("DEP 94", 1420), ("DEP 96", 1770)]),
    (11, "xxxx0700966", [("XTR 19", 23600)]),
    (12, "xxxx0701129", [("XTR 10", 13100)]),
    (13, "xxxx0702594", [("XTR 02", 2400)]),
    (14, "xxxx0705124", [("XTR 13", 28300)]),
    (15, "xxxx0705910", [("XTR 11", 18310)]),
    (16, "xxxx0706033", [("XTR 06", 8925)]),
    (17, "xxxx0706389", [("XTR 07", 8925)]),
    (18, "xxxx0710558", [("XTR 05", 8925)]),
    (19, "xxxx0711050", [("XTR 01", 2400)]),
    (20, "xxxx0711343", [("XTR 12", 28000)]),
    (21, "xxxx0711657", [("XTR 09", 23580)]),
    (22, "xxxx0712268", [("XTR 16", 6684), ("XTR 17", 3971), ("XTR 03", 10000)]),
    (23, "xxxx0713095", [("XTR 15", 23000), ("DEP 97", 2320)]),
    (24, "xxxx0713686", [("XTR 22", 15000)]),
]


def _make_pl_rows():
    rows = []
    for page_no, pk, lines in PL_GROUND_TRUTH:
        for idx, (box, wt) in enumerate(lines, 1):
            rows.append({
                "page_no": page_no,
                "line_no": idx,
                "packing_no": pk,
                "box_id": box,
                "gross_weight_kg": wt,
                "ocr_confidence": 96,
                "word_count": 20,
            })
    return rows


def _make_inv_rows():
    # Rows 1-25 (30 sub-lines) across pages 1-2, plus rows 26-82 (no PL uploaded) on pages 2-13
    inv_specs = [
        (1, 1, "MAFI18-CNEU1621100", "XTR 29", 53050),
        (1, 2, "MAFI15-LMCU6150260", "XTR 24", 89600),
        (1, 3, "MAFI12-MBLU4100327", "XTR 25", 90000),
        (1, 4, "MAFI12-MBLU4100332", "XTR 26", 90000),
        (1, 5, "MAFI15-NODZ6120037", "XTR 28", 75000),
        (1, 6, "MAFI15-NODZ6120037", "XTR 27", 40000),
        (1, 7, "xxxx0700272", "XTR 08", 30250),
        (1, 8, "xxxx0700863", "XTR 14", 29400),
        (1, 9, "xxxx0700919", "XTR 4", 8925),
        (1, 10, "xxxx0700945", "XTR 18", 18010),
        (1, 10, "xxxx0700945", "DEP 94", 1420),
        (1, 10, "xxxx0700945", "DEP 96", 1770),
        (1, 11, "xxxx0700966", "XTR 19", 23600),
        (1, 12, "xxxx0701129", "XTR 10", 13100),
        (1, 13, "xxxx0702594", "XTR 02", 2400),
        (1, 14, "xxxx0705124", "XTR 13", 28300),
        (1, 15, "xxxx0705910", "XTR 11", 18310),
        (1, 16, "xxxx0706033", "XTR 06", 8925),
        (1, 17, "xxxx0706389", "XTR 07", 8925),
        (1, 18, "xxxx0710558", "XTR 05", 8925),
        (1, 19, "xxxx0711050", "XTR 01", 2400),
        (1, 20, "xxxx0711343", "XTR 12", 28000),
        (1, 21, "xxxx0711657", "XTR 09", 23580),
        (1, 22, "xxxx0712268", "XTR 16", 6684),
        (1, 22, "xxxx0712268", "XTR 17", 3971),
        (1, 22, "xxxx0712268", "XTR 03", 10000),
        (1, 23, "xxxx0713095", "XTR 15", 23000),
        (1, 23, "xxxx0713095", "DEP 97", 2320),
        (2, 24, "xxxx0713686", "XTR 22", 15000),
        (2, 25, "XXXX0194256", "XTR 23", 50000),
    ]
    rows = []
    for p, rno, pk, box, wt in inv_specs:
        rows.append({
            "page_no": p,
            "row_number": rno,
            "packing_no": pk,
            "box_id": box,
            "gross_weight_kg": wt,
            "ocr_confidence": 96,
            "word_count": 25,
        })
    # Rows 26..82 on pages 2..13
    for rno in range(26, 83):
        p = 2 + (rno - 24) // 5
        rows.append({
            "page_no": p,
            "row_number": rno,
            "packing_no": f"XXXX09{rno:05d}",
            "box_id": f"XTR {rno}",
            "gross_weight_kg": 10000,
            "ocr_confidence": 95,
            "word_count": 20,
        })
    return rows


def test_t1_pl_24_pages_30_lines_and_duplicates_preserved():
    pl_recs, pl_rows, warnings = build_page_records("PL", 24, _make_pl_rows())
    assert len(pl_recs) == 24
    assert len(pl_rows) == 30
    pages_present = {r["page_no"] for r in pl_rows}
    assert 2 in pages_present and 3 in pages_present


def test_t2_invoice_30_sublines_real_source_pages():
    _, inv_rows, _ = build_page_records("INV", 13, _make_inv_rows())
    first_30 = [r for r in inv_rows if r["row_number"] <= 25]
    assert len(first_30) == 30
    assert any(r["page_no"] > 1 for r in first_30)


def test_t3_normalization_reproduces_canonical_ids():
    assert normalize_id("xxxx0700863")["normalized"] == "XXXX0700863"
    assert normalize_id("XXX0194256")["normalized"] == "XXXX0194256"
    assert normalize_id("MAF1 12")["normalized"] == "MAFI12"
    assert normalize_id("MAFI12-MBLU4100327")["normalized"] == "MAFI12MBLU4100327"


def test_t4_mafi_disambiguation_no_cross_matching():
    _, pl_rows, _ = build_page_records("PL", 24, _make_pl_rows())
    _, inv_rows, _ = build_page_records("INV", 13, _make_inv_rows())
    rep = reconcile_pl_and_invoice(pl_rows, inv_rows)
    by_pl_page = {r["pl_page"]: r for r in rep["items"] if r.get("pl_page")}
    assert by_pl_page[2]["packing_code"] == "MAFI12MBLU4100327"
    assert by_pl_page[3]["packing_code"] == "MAFI12MBLU4100332"
    assert by_pl_page[5]["packing_code"] == "MAFI15LMCU6150260"
    assert by_pl_page[6]["packing_code"] == "MAFI18CNEU1621100"
    p4_items = [r for r in rep["items"] if r.get("pl_page") == 4]
    assert len(p4_items) == 2
    assert all(r["packing_code"] == "MAFI15NODZ6120037" for r in p4_items)


def test_t5_no_false_inequality_on_identical_normalized_strings():
    _, pl_rows, _ = build_page_records("PL", 24, _make_pl_rows())
    _, inv_rows, _ = build_page_records("INV", 13, _make_inv_rows())
    rep = reconcile_pl_and_invoice(pl_rows, inv_rows)
    for item in rep["items"]:
        assert "≠" not in item["result_text"], f"Unexpected mismatch: {item}"


def test_t6_all_24_matched_and_rows_26_82_no_pl_uploaded():
    _, pl_rows, _ = build_page_records("PL", 24, _make_pl_rows())
    _, inv_rows, _ = build_page_records("INV", 13, _make_inv_rows())
    rep = reconcile_pl_and_invoice(pl_rows, inv_rows)
    assert rep["summary"]["matched"] == 30
    assert rep["summary"]["mismatch"] == 0
    assert rep["summary"]["no_pl_uploaded"] == 57  # rows 26..82


def test_t7_corrupt_blank_page_preserved_as_failed():
    rows = [r for r in _make_pl_rows() if r["page_no"] != 8]
    pl_recs, pl_rows, warnings = build_page_records("PL", 24, rows, page_meta={8: {"ocr_confidence": 0}})
    assert len(pl_recs) == 24
    p8_rec = next(r for r in pl_recs if r["page_no"] == 8)
    assert p8_rec["status"] == "FAILED"
    assert p8_rec["ocr_confidence"] == 0
    assert any("Page 8: FAILED" in w for w in warnings)


def test_t8_deterministic_rerun():
    _, pl_rows, _ = build_page_records("PL", 24, _make_pl_rows())
    _, inv_rows, _ = build_page_records("INV", 13, _make_inv_rows())
    rep1 = reconcile_pl_and_invoice(pl_rows, inv_rows)
    rep2 = reconcile_pl_and_invoice(pl_rows, inv_rows)
    assert rep1 == rep2


def test_t9_synthetic_supplier_alphanumeric_profile():
    from app.services.id_normalizer import normalize_with_profile
    res = normalize_with_profile("pl-2026-001", id_regexes=[r"^PL2026\d{3}$"])
    assert res["valid"] is True
    assert res["normalized"] == "PL2026001"


def test_t10_synthetic_persian_digits_profile():
    from app.services.id_normalizer import normalize_with_profile
    res = normalize_with_profile("پک-۱۲۳۴۵", id_regexes=[r"^پک\d{5}$"])
    assert res["valid"] is True
    assert res["normalized"] == "پک12345"


def test_t11_multi_pl_files_duplicate_across_files_and_no_pl():
    _, pl1, _ = build_page_records("PL_A", 1, [{"page_no": 1, "packing_no": "XXXX0700863", "box_id": "XTR 14", "gross_weight_kg": 29400}])
    _, pl2, _ = build_page_records("PL_B", 1, [{"page_no": 1, "packing_no": "XXXX0700863", "box_id": "XTR 14", "gross_weight_kg": 29400}])
    _, inv, _ = build_page_records("INV_1", 1, [
        {"page_no": 1, "row_number": 1, "packing_no": "XXXX0700863", "box_id": "XTR 14", "gross_weight_kg": 29400},
        {"page_no": 1, "row_number": 2, "packing_no": "XXXX0999999", "box_id": "XTR 99", "gross_weight_kg": 5000},
    ])
    rep = reconcile_pl_and_invoice(pl1 + pl2, inv)
    assert any(r.get("discrepancy_type") == "DUPLICATE_ACROSS_FILES" for r in rep["items"])
    assert rep["summary"]["no_pl_uploaded"] == 1


def test_t12_row_sequence_completeness_and_part1_total():
    from app.services.reconciliation_engine import ensure_row_sequence_completeness
    inv_rows = _make_inv_rows()
    for r in inv_rows:
        if r["row_number"] <= 6:
            r["part_no"] = "PART 01"
    res = ensure_row_sequence_completeness(inv_rows, expected_max=82)
    assert res["found_count"] == 82
    assert res["expected_count"] == 82
    assert res["missing_row_numbers"] == []
    assert res["completeness_ok"] is True
    assert res["part_totals"]["PART 1"] == 437650.0


def test_t13_eu_us_numbers_container_last7_and_xtr13_weight_diff():
    from app.services.reconciliation_engine import (
        compute_weighted_row_diff,
        container_last7,
        parse_eu_or_us_number,
    )
    assert parse_eu_or_us_number("26200,00") == 26200.0
    assert parse_eu_or_us_number("26,200") == 26200.0
    assert container_last7("XXXX0700863") == "0700863"
    diff = compute_weighted_row_diff(
        {"packing_no": "XXXX0705124", "box_id": "XTR 13", "gross_weight_kg": "26,500"},
        {"packing_no": "XXXX0705124", "box_id": "XTR 13", "gross_weight_kg": "26,300"},
    )
    assert diff["weight_diff_pct"] == 0.75
