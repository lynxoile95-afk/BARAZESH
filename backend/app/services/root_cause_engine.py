from __future__ import annotations

from collections import defaultdict
from typing import Any

from .consistency_engine import DetectedDiscrepancy
from .extraction_engine import DOC_TYPE_LABELS, FIELD_DEFINITIONS


def analyze_root_causes_and_actions(
    discrepancies: list[DetectedDiscrepancy],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Enriches discrepancies with Root Cause diagnostics, builds the Impact Network,
    and ranks Action Priority items by highest risk score reduction.
    """
    enriched_discrepancies: list[dict[str, Any]] = []
    # Group discrepancies by root document + field to build the Impact Network
    impact_clusters: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for disc in discrepancies:
        outlier = disc.outlier_doc_type
        fk = disc.field_key
        field_fa, field_en = FIELD_DEFINITIONS.get(fk, ("اسناد پایه", "Core Documents"))

        if fk == "mandatory_documents":
            doc_fa = "، ".join(DOC_TYPE_LABELS.get(d, (d, d))[0] for d in disc.documents_involved)
            doc_en = ", ".join(DOC_TYPE_LABELS.get(d, (d, d))[1] for d in disc.documents_involved)
            rc_fa = f"منشأ احتمالی: عدم بارگذاری اسناد الزامی ({doc_fa}) پیش از مرحله تطبیق نهایی."
            rc_en = f"Probable Root Cause: Mandatory trade documents ({doc_en}) have not yet been uploaded."
            impact_group = f"missing_docs::{','.join(disc.documents_involved)}"
        elif outlier:
            out_fa, out_en = DOC_TYPE_LABELS.get(outlier, (outlier, outlier))
            other_docs_fa = " و ".join(
                DOC_TYPE_LABELS.get(d, (d, d))[0] for d in disc.documents_involved if d != outlier
            )
            other_docs_en = " & ".join(
                DOC_TYPE_LABELS.get(d, (d, d))[1] for d in disc.documents_involved if d != outlier
            )
            rc_fa = (
                f"منشأ احتمالی: خطای ثبت اطلاعات اولیه در «{out_fa}» "
                f"(مقدار فعلی با اجماع {other_docs_fa or 'سایر اسناد'} هم‌خوانی ندارد؛ مقدار مرجع پیشنهادی: {disc.consensus_value or '—'})."
            )
            rc_en = (
                f"Probable Root Cause: Initial data entry error in {out_en} "
                f"(diverges from {other_docs_en or 'reference documents'}; consensus value: {disc.consensus_value or '—'})."
            )
            impact_group = f"{outlier}::{fk}"
        else:
            rc_fa = f"منشأ احتمالی: ناهماهنگی نسخه ویرایشی اسناد در فیلد «{field_fa}»."
            rc_en = f"Probable Root Cause: Document version desynchronization on field '{field_en}'."
            impact_group = f"general::{fk}"

        item = {
            "rule_code": disc.rule_code,
            "field_key": disc.field_key,
            "title_fa": disc.title_fa,
            "title_en": disc.title_en,
            "description_fa": disc.description_fa,
            "description_en": disc.description_en,
            "severity": disc.severity,
            "documents_involved": disc.documents_involved,
            "values_by_doc": disc.values_by_doc,
            "diff_percent": disc.diff_percent,
            "root_cause_fa": rc_fa,
            "root_cause_en": rc_en,
            "root_document_type": outlier,
            "consensus_value": disc.consensus_value,
            "impact_group": impact_group,
            "risk_points": disc.risk_points,
        }
        enriched_discrepancies.append(item)
        impact_clusters[impact_group].append(item)

    # Also group root document issues to show multi-discrepancy ripple effect in Impact Network
    by_root_doc: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in enriched_discrepancies:
        key = item["root_document_type"] or "multi_doc"
        by_root_doc[key].append(item)

    impact_network: list[dict[str, Any]] = []
    for root_doc, items in by_root_doc.items():
        doc_fa, doc_en = DOC_TYPE_LABELS.get(root_doc, ("چندسندی", "Multi-Document"))
        affected_set: list[str] = []
        for it in items:
            for d in it["documents_involved"]:
                if d not in affected_set:
                    affected_set.append(d)
        total_pts = sum(int(it["risk_points"]) for it in items)
        impact_network.append({
            "root_document_type": root_doc,
            "root_document_label_fa": doc_fa,
            "root_document_label_en": doc_en,
            "discrepancies_resolved_count": len(items),
            "downstream_documents": affected_set,
            "total_risk_reduction": total_pts,
            "fields_affected": [it["field_key"] for it in items],
        })
    impact_network.sort(key=lambda x: x["total_risk_reduction"], reverse=True)

    # Build Action Priority Items sorted by highest risk_reduction
    actions: list[dict[str, Any]] = []
    for group_key, group_items in impact_clusters.items():
        primary = group_items[0]
        fk = primary["field_key"]
        outlier = primary["root_document_type"]
        pts = sum(int(x["risk_points"]) for x in group_items)
        # Count pairwise conflicts resolved across involved documents
        docs_inv = primary["documents_involved"]
        pairwise_conflicts = max(len(group_items), len(docs_inv) - 1)

        if fk == "mandatory_documents":
            missing_fa = "، ".join(DOC_TYPE_LABELS.get(d, (d, d))[0] for d in docs_inv)
            missing_en = ", ".join(DOC_TYPE_LABELS.get(d, (d, d))[1] for d in docs_inv)
            title_fa = f"بارگذاری فوری اسناد ناقص ({missing_fa})"
            title_en = f"Upload Missing Mandatory Documents ({missing_en})"
            desc_fa = f"بارگذاری {missing_fa} برای تکمیل زنجیره تطبیق سهند اسناد حمل و تجاری و کاهش {pts} واحد ریسک."
            desc_en = f"Upload {missing_en} to complete cross-document verification and reduce risk score by {pts} points."
            suggested = None
        else:
            field_fa, field_en = FIELD_DEFINITIONS.get(fk, (fk, fk))
            out_fa, out_en = DOC_TYPE_LABELS.get(outlier or "", (outlier or "سند", outlier or "Document"))
            consensus = primary.get("consensus_value") or ""
            # Extract clean numeric/code value if consensus has unit
            suggested = consensus.split()[0] if consensus else None
            title_fa = f"اصلاح «{field_fa}» در {out_fa}" + (f" به مقدار {consensus}" if consensus else "")
            title_en = f"Correct '{field_en}' in {out_en}" + (f" to {consensus}" if consensus else "")
            desc_fa = (
                f"درخواست اصلاحیه (Amendment) یا ویرایش «{field_fa}» در {out_fa}؛ "
                f"این اقدام هم‌زمان {pairwise_conflicts} حلقه عدم تطابق بین اسناد را برطرف کرده و ریسک را تا {pts} واحد کاهش می‌دهد."
            )
            desc_en = (
                f"Issue amendment or verify '{field_en}' on {out_en}; "
                f"resolves {pairwise_conflicts} cross-document conflict link(s) and lowers risk by {pts} points."
            )

        actions.append({
            "title_fa": title_fa,
            "title_en": title_en,
            "description_fa": desc_fa,
            "description_en": desc_en,
            "target_field_key": None if fk == "mandatory_documents" else fk,
            "target_doc_type": outlier,
            "suggested_value": suggested,
            "affected_documents": docs_inv,
            "resolves_discrepancy_count": pairwise_conflicts,
            "risk_reduction": pts,
        })

    actions.sort(key=lambda a: a["risk_reduction"], reverse=True)
    for idx, act in enumerate(actions, start=1):
        act["priority_rank"] = idx

    return enriched_discrepancies, impact_network, actions
