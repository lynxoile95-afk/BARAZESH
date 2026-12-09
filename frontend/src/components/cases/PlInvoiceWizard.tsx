import { AnalysisProgress } from "./AnalysisProgress";
import React, { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  FileSpreadsheet,
  Plus,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Trash2,
  UploadCloud,
  XCircle,
} from "lucide-react";
import { ApiError, apiFetch } from "../../api/client";
import { localizeDigits } from "../../i18n/formatters";
import { tText } from "../../i18n/translations";

export interface LineItemRow {
  row_number: number;
  item_name: string;
  hs_code: string;
  quantity: number | null;
  unit: string;
  gross_weight_kg: number | null;
  word_count?: number;
  page_count?: number;
  ocr_confidence?: number;
}

interface Props {
  caseId: string;
  lang: "fa" | "en";
  onRefreshCase: () => Promise<void>;
  onProceedNextStep: () => void;
}

export const PlInvoiceWizard: React.FC<Props> = ({
  caseId,
  lang,
  onRefreshCase,
  onProceedNextStep,
}) => {
  const [plFilename, setPlFilename] = useState<string | null>(null);
  const [plItems, setPlItems] = useState<LineItemRow[]>([]);
  const [invFilename, setInvFilename] = useState<string | null>(null);
  const [invItems, setInvItems] = useState<LineItemRow[]>([]);

  const [uploadingPl, setUploadingPl] = useState(false);
  const [plJob, setPlJob] = useState<{ percent: number; stage: string; page_done: number; page_total: number }>({
    percent: 0,
    stage: "",
    page_done: 0,
    page_total: 0,
  });
  const [plPageNum, setPlPageNum] = useState(1);
  const [invPageNum, setInvPageNum] = useState(1);
  const PAGE_SIZE = 20;
  const [invJob, setInvJob] = useState<{ percent: number; stage: string; page_done: number; page_total: number }>({
    percent: 0,
    stage: "",
    page_done: 0,
    page_total: 0,
  });
  const [uploadingInv, setUploadingInv] = useState(false);
  const [comparing, setComparing] = useState(false);
  const [confirming, setConfirming] = useState(false);

  const [report, setReport] = useState<any | null>(null);
  const [msg, setMsg] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const loadLineItems = useCallback(async () => {
    try {
      const [plRes, invRes] = await Promise.all([
        apiFetch<any>(`/api/cases/${caseId}/line-items/packing_list`),
        apiFetch<any>(`/api/cases/${caseId}/line-items/invoice`),
      ]);
      setPlFilename(plRes.filename || null);
      setPlItems(plRes.items || []);
      setInvFilename(invRes.filename || null);
      setInvItems(invRes.items || []);
    } catch {
      // ignore initial load error
    }
  }, [caseId]);

  useEffect(() => {
    void loadLineItems();
  }, [loadLineItems]);

  const handleUploadDoc = async (docType: "packing_list" | "invoice", file: File) => {
    const setBusy = docType === "packing_list" ? setUploadingPl : setUploadingInv;
    const setItems = docType === "packing_list" ? setPlItems : setInvItems;
    setBusy(true);
    setMsg(null);
    setItems([]);
    setReport(null);
    try {
      const fd = new FormData();
      fd.append("doc_type", docType);
      fd.append("file", file);
      await apiFetch(`/api/cases/${caseId}/documents`, {
        method: "POST",
        body: fd,
      });
      const res = await apiFetch<any>(`/api/cases/${caseId}/line-items/${docType}`);
      const extracted = res.items || [];
      const wc = Number(res.word_count || 0);
      const pc = Number(res.page_count || 1);
      const ocrPct = Number(res.ocr_confidence || 0);
      const finalRows: LineItemRow[] =
        extracted.length > 0
          ? extracted.map((r: any) => ({
              ...r,
              word_count: r.word_count ?? wc,
              page_count: r.page_count ?? pc,
              ocr_confidence: r.ocr_confidence ?? ocrPct,
            }))
          : [
              {
                row_number: 1,
                item_name: docType === "packing_list" ? "packing list" : "فاکتور خرید",
                hs_code: "",
                quantity: null,
                unit: "UNIT",
                gross_weight_kg: null,
                word_count: wc,
                page_count: pc,
                ocr_confidence: ocrPct,
              },
            ];
      if (docType === "packing_list") {
        setPlFilename(res.filename || file.name);
        setPlItems(finalRows);
      } else {
        setInvFilename(res.filename || file.name);
        setInvItems(finalRows);
      }
      await onRefreshCase();
      setMsg({
        type: wc > 0 ? "ok" : "err",
        text: tText(
          lang,
          `مدرکی با عنوان «${res.filename || file.name}» بارگذاری شد؛ شامل ${localizeDigits(wc, lang)} کلمه بود و ${localizeDigits(ocrPct, lang)}٪ به‌صورت موفق OCR شده است.`,
          `Document "${res.filename || file.name}" uploaded; contained ${wc} words and ${ocrPct}% was successfully OCR'd.`
        ),
      });
    } catch (err) {
      setMsg({
        type: "err",
        text: err instanceof ApiError ? err.localized(lang) : "Upload failed",
      });
    } finally {
      setBusy(false);
    }
  };

  const handleCompare = async () => {
    const validPl = plItems.filter((r) => r.item_name.trim() !== "");
    const validInv = invItems.filter((r) => r.item_name.trim() !== "");
    if (validPl.length === 0 || validInv.length === 0) {
      setMsg({
        type: "err",
        text: tText(
          lang,
          "برای تحلیل و مقایسه، هر دو جدول Packing List و فاکتور خرید باید حداقل یک ردیف با «شرح کالا» تکمیل‌شده داشته باشند.",
          "Both Packing List and Commercial Invoice must have at least one row with a filled Item Description."
        ),
      });
      return;
    }
    setComparing(true);
    setMsg(null);
    try {
      const res = await apiFetch<any>(`/api/cases/${caseId}/compare-pl-invoice`, {
        method: "POST",
        body: JSON.stringify({
          packing_list_items: validPl,
          invoice_items: validInv,
        }),
      });
      if (res.error) {
        setReport(null);
        setMsg({
          type: "err",
          text: lang === "fa" ? res.message_fa : res.message_en,
        });
      } else {
        setReport(res);
      }
    } catch (err) {
      setMsg({
        type: "err",
        text: err instanceof ApiError ? err.localized(lang) : "Comparison failed",
      });
    } finally {
      setComparing(false);
    }
  };

  const handleConfirm = async () => {
    setConfirming(true);
    try {
      await apiFetch(`/api/cases/${caseId}/confirm-pl-invoice`, {
        method: "POST",
        body: JSON.stringify({
          summary: `err=${report?.overall_error_probability ?? 0}%, discrepancies=${report?.discrepancy_count ?? 0}`,
        }),
      });
      await onRefreshCase();
      onProceedNextStep();
    } catch (err) {
      setMsg({
        type: "err",
        text: err instanceof ApiError ? err.localized(lang) : "Confirm failed",
      });
    } finally {
      setConfirming(false);
    }
  };

  const handleCancelAndFix = () => {
    setReport(null);
    setMsg({
      type: "ok",
      text: tText(
        lang,
        "گزارش لغو شد. می‌توانید ردیف‌های فاکتور را اصلاح کرده یا فاکتور جدید را در مرحله ۲ پیوست کنید.",
        "Cancelled. You can edit the invoice rows or upload a corrected Commercial Invoice in Step 2."
      ),
    });
  };

  const updateRow = (
    setter: React.Dispatch<React.SetStateAction<LineItemRow[]>>,
    idx: number,
    key: keyof LineItemRow,
    val: string
  ) => {
    setter((prev) =>
      prev.map((row, i) => {
        if (i !== idx) return row;
        if (key === "quantity" || key === "gross_weight_kg") {
          const num = val.trim() === "" ? null : Number(val);
          return { ...row, [key]: Number.isNaN(num) ? null : num };
        }
        return { ...row, [key]: val };
      })
    );
  };

  const addEmptyRow = (setter: React.Dispatch<React.SetStateAction<LineItemRow[]>>) => {
    setter((prev) => [
      ...prev,
      {
        row_number: prev.length + 1,
        item_name: "",
        hs_code: "",
        quantity: null,
        unit: "MT",
        gross_weight_kg: null,
      },
    ]);
  };

  const removeRow = (setter: React.Dispatch<React.SetStateAction<LineItemRow[]>>, idx: number) => {
    setter((prev) =>
      prev
        .filter((_, i) => i !== idx)
        .map((row, i) => ({ ...row, row_number: i + 1 }))
    );
  };

  return (
    <div className="space-y-6">
      {msg && (
        <div
          className="p-3.5 rounded-xl text-sm font-semibold flex items-center gap-2"
          style={{
            backgroundColor: msg.type === "ok" ? "var(--color-emerald-bg)" : "var(--color-terracotta-bg)",
            color: msg.type === "ok" ? "var(--color-emerald)" : "var(--color-terracotta)",
          }}
        >
          {msg.type === "ok" ? <CheckCircle2 className="w-4 h-4 shrink-0" /> : <ShieldAlert className="w-4 h-4 shrink-0" />}
          <span>{msg.text}</span>
        </div>
      )}

      {/* ================= STEP 1: PACKING LIST ================= */}
      <div className="arena-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="text-xs font-bold px-2.5 py-0.5 rounded-full bg-[#0E8C9B]/15 text-[#0E8C9B]">
              {tText(lang, "مرحله ۱", "Step 1")}
            </span>
            <h3 className="text-base font-bold mt-1.5 mb-0 flex items-center gap-2">
              <FileSpreadsheet className="w-5 h-5 text-[#0E8C9B]" />
              <span>
                {tText(
                  lang,
                  "بارگذاری PACKING LIST و استخراج هوشمند ردیف‌ها (RAG)",
                  "Upload PACKING LIST & RAG Line-Item Extraction"
                )}
              </span>
            </h3>
            {plFilename && (
              <p className="text-xs m-0 mt-1" style={{ color: "var(--color-ink-muted)" }}>
                {tText(lang, "فایل فعال:", "Active file:")} <strong dir="ltr">{plFilename}</strong>
              </p>
            )}
          </div>

          <label className="btn-turquoise px-4 py-2 text-xs font-bold cursor-pointer inline-flex items-center gap-2">
            <UploadCloud className="w-4 h-4" />
            <span>
              {uploadingPl
                ? tText(lang, "در حال استخراج RAG...", "Extracting...")
                : tText(lang, "بارگذاری Packing List", "Upload Packing List")}
            </span>
            <input
              type="file"
              accept=".pdf,.png,.jpg,.jpeg"
              className="hidden"
              disabled={uploadingPl}
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) void handleUploadDoc("packing_list", f);
                e.currentTarget.value = "";
              }}
            />
          </label>
        </div>

        {plItems.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr style={{ backgroundColor: "var(--color-bg-elevated)" }}>
                  <th className="p-2 text-start border-b">#</th>
                  <th className="p-2 text-start border-b">{tText(lang, "شرح کالا", "Item Description")}</th>
                  <th className="p-2 text-start border-b">{tText(lang, "تعداد کلمه استخراجی", "Extracted Words")}</th>
                  <th className="p-2 text-start border-b">{tText(lang, "تعداد صفحه", "Pages")}</th>
                  <th className="p-2 text-start border-b">{tText(lang, "درصد موفقیت RAG (OCR & Embedding)", "RAG Success (OCR & Embedding)")}</th>
                  <th className="p-2 text-center border-b">{tText(lang, "حذف", "Del")}</th>
                </tr>
              </thead>
              <tbody>
                {plItems.map((row, idx) => (
                  <tr key={idx} className="border-b" style={{ borderColor: "var(--color-border)" }}>
                    <td className="p-2 font-bold">{localizeDigits(row.row_number, lang)}</td>
                    <td className="p-2">
                      <input
                        type="text"
                        placeholder={tText(lang, "شرح کالا...", "Item description...")}
                        value={row.item_name}
                        onChange={(e) => updateRow(setPlItems, idx, "item_name", e.target.value)}
                        className="w-full px-2 py-1 rounded border bg-transparent text-xs"
                        style={{ borderColor: "var(--color-border)" }}
                      />
                    </td>
                    <td className="p-2">
                      <input
                        type="text"
                        readOnly
                        dir="ltr"
                        value={row.word_count !== undefined ? String(row.word_count) : "0"}
                        className="w-24 px-2 py-1 rounded border bg-transparent text-xs text-center"
                        style={{ borderColor: "var(--color-border)" }}
                      />
                    </td>
                    <td className="p-2">
                      <input
                        type="text"
                        readOnly
                        dir="ltr"
                        value={row.page_count !== undefined ? String(row.page_count) : "1"}
                        className="w-20 px-2 py-1 rounded border bg-transparent text-xs text-center"
                        style={{ borderColor: "var(--color-border)" }}
                      />
                    </td>
                    <td className="p-2">
                      <input
                        type="text"
                        readOnly
                        dir="ltr"
                        value={row.ocr_confidence !== undefined ? `${row.ocr_confidence}%` : "0%"}
                        className="w-24 px-2 py-1 rounded border bg-transparent text-xs text-center font-bold"
                        style={{ borderColor: "var(--color-border)" }}
                      />
                    </td>
                    <td className="p-2 text-center">
                      <button
                        type="button"
                        onClick={() => removeRow(setPlItems, idx)}
                        title={tText(lang, "حذف ردیف", "Delete row")}
                        className="p-1 text-[#A8452A] hover:opacity-75 bg-transparent border-0 cursor-pointer"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <button
              type="button"
              onClick={() => addEmptyRow(setPlItems)}
              className="mt-2 text-xs font-semibold text-[#0E8C9B] inline-flex items-center gap-1 bg-transparent border-0 cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>{tText(lang, "افزودن ردیف به Packing List", "Add Row to Packing List")}</span>
            </button>
          </div>
        ) : (
          <AnalysisProgress
            status={uploadingPl ? "processing" : "idle"}
            targetPercent={uploadingPl ? Math.max(5, plJob.percent) : 0}
            stageLabel={plJob.stage || tText(lang, "در حال پردازش و استخراج هوشمند (OCR + RAG)...", "Processing (OCR + RAG)...")}
            pageDone={plJob.page_done}
            pageTotal={plJob.page_total}
            idleHint={tText(lang, "برای شروع، فایل را بارگذاری کنید", "Upload a file to begin")}
          />
        )}
      </div>

      {/* ================= STEP 2: COMMERCIAL INVOICE ================= */}
      <div className="arena-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="text-xs font-bold px-2.5 py-0.5 rounded-full bg-[#C9A227]/20 text-[#C9A227]">
              {tText(lang, "مرحله ۲", "Step 2")}
            </span>
            <h3 className="text-base font-bold mt-1.5 mb-0 flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-[#C9A227]" />
              <span>
                {tText(
                  lang,
                  "بارگذاری فاکتور خرید (Commercial Invoice) و استخراج داده‌ها",
                  "Upload Commercial Invoice & Extract Line Items"
                )}
              </span>
            </h3>
            {invFilename && (
              <p className="text-xs m-0 mt-1" style={{ color: "var(--color-ink-muted)" }}>
                {tText(lang, "فایل فعال:", "Active file:")} <strong dir="ltr">{invFilename}</strong>
              </p>
            )}
          </div>

          <label className="btn-turquoise px-4 py-2 text-xs font-bold cursor-pointer inline-flex items-center gap-2">
            <UploadCloud className="w-4 h-4" />
            <span>
              {uploadingInv
                ? tText(lang, "در حال استخراج RAG...", "Extracting...")
                : tText(lang, "بارگذاری قرارداد خرید", "Upload Purchase Contract")}
            </span>
            <input
              type="file"
              accept=".pdf,.png,.jpg,.jpeg"
              className="hidden"
              disabled={uploadingInv}
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) void handleUploadDoc("invoice", f);
                e.currentTarget.value = "";
              }}
            />
          </label>
        </div>

        {invItems.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr style={{ backgroundColor: "var(--color-bg-elevated)" }}>
                  <th className="p-2 text-start border-b">#</th>
                  <th className="p-2 text-start border-b">{tText(lang, "شرح کالا", "Item Description")}</th>
                  <th className="p-2 text-start border-b">{tText(lang, "تعداد کلمه استخراجی", "Extracted Words")}</th>
                  <th className="p-2 text-start border-b">{tText(lang, "تعداد صفحه", "Pages")}</th>
                  <th className="p-2 text-start border-b">{tText(lang, "درصد موفقیت RAG (OCR & Embedding)", "RAG Success (OCR & Embedding)")}</th>
                  <th className="p-2 text-center border-b">{tText(lang, "حذف", "Del")}</th>
                </tr>
              </thead>
              <tbody>
                {invItems.map((row, idx) => (
                  <tr key={idx} className="border-b" style={{ borderColor: "var(--color-border)" }}>
                    <td className="p-2 font-bold">{localizeDigits(row.row_number, lang)}</td>
                    <td className="p-2">
                      <input
                        type="text"
                        placeholder={tText(lang, "شرح کالا...", "Item description...")}
                        value={row.item_name}
                        onChange={(e) => updateRow(setInvItems, idx, "item_name", e.target.value)}
                        className="w-full px-2 py-1 rounded border bg-transparent text-xs"
                        style={{ borderColor: "var(--color-border)" }}
                      />
                    </td>
                    <td className="p-2">
                      <input
                        type="text"
                        readOnly
                        dir="ltr"
                        value={row.word_count !== undefined ? String(row.word_count) : "0"}
                        className="w-24 px-2 py-1 rounded border bg-transparent text-xs text-center"
                        style={{ borderColor: "var(--color-border)" }}
                      />
                    </td>
                    <td className="p-2">
                      <input
                        type="text"
                        readOnly
                        dir="ltr"
                        value={row.page_count !== undefined ? String(row.page_count) : "1"}
                        className="w-20 px-2 py-1 rounded border bg-transparent text-xs text-center"
                        style={{ borderColor: "var(--color-border)" }}
                      />
                    </td>
                    <td className="p-2">
                      <input
                        type="text"
                        readOnly
                        dir="ltr"
                        value={row.ocr_confidence !== undefined ? `${row.ocr_confidence}%` : "0%"}
                        className="w-24 px-2 py-1 rounded border bg-transparent text-xs text-center font-bold"
                        style={{ borderColor: "var(--color-border)" }}
                      />
                    </td>
                    <td className="p-2 text-center">
                      <button
                        type="button"
                        onClick={() => removeRow(setInvItems, idx)}
                        title={tText(lang, "حذف ردیف", "Delete row")}
                        className="p-1 text-[#A8452A] hover:opacity-75 bg-transparent border-0 cursor-pointer"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <button
              type="button"
              onClick={() => addEmptyRow(setInvItems)}
              className="mt-2 text-xs font-semibold text-[#0E8C9B] inline-flex items-center gap-1 bg-transparent border-0 cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>{tText(lang, "افزودن ردیف به فاکتور", "Add Row to Invoice")}</span>
            </button>
          </div>
        ) : (
          <AnalysisProgress
            status={uploadingInv ? "processing" : "idle"}
            targetPercent={uploadingInv ? Math.max(5, invJob.percent) : 0}
            stageLabel={invJob.stage || tText(lang, "در حال پردازش و استخراج هوشمند (OCR + RAG)...", "Processing (OCR + RAG)...")}
            pageDone={invJob.page_done}
            pageTotal={invJob.page_total}
            idleHint={tText(lang, "برای شروع، فایل فاکتور را بارگذاری کنید", "Upload an invoice file to begin")}
          />
        )}

        <div className="pt-2 flex flex-col items-end gap-2">
          {msg && msg.type === "err" && (
            <div
              className="w-full p-3 rounded-xl text-xs font-semibold flex items-center gap-2"
              style={{
                backgroundColor: "var(--color-terracotta-bg)",
                color: "var(--color-terracotta)",
              }}
            >
              <ShieldAlert className="w-4 h-4 shrink-0" />
              <span>{msg.text}</span>
            </div>
          )}
          <button
            type="button"
            disabled={comparing}
            onClick={() => void handleCompare()}
            className="btn-turquoise px-6 py-2.5 text-sm font-bold inline-flex items-center gap-2 disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${comparing ? "animate-spin" : ""}`} />
            <span>
              {comparing
                ? tText(lang, "در حال تحلیل و مقایسه...", "Analyzing...")
                : tText(lang, "تحلیل و مقایسه با PACKING LIST", "Analyze & Compare with PACKING LIST")}
            </span>
          </button>
        </div>
      </div>

      {/* ================= STEP 3: COMPARISON REPORT & DECISION ================= */}
      {report && (
        <div className="arena-card p-5 space-y-5 border-2" style={{ borderColor: "var(--color-gold)" }}>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h3 className="text-base font-bold m-0 flex items-center gap-2">
              <AlertTriangle className="w-5 h-5 text-[#C9A227]" />
              <span>
                {tText(
                  lang,
                  "گزارش تحلیل و مقایسه فاکتور با PACKING LIST",
                  "Invoice vs. PACKING LIST Verification Report"
                )}
              </span>
            </h3>
            <button
              type="button"
              onClick={async () => {
                const token = localStorage.getItem("access_token") || "";
                const res = await fetch(`/api/cases/${caseId}/export-reconciliation-xlsx`, {
                  method: "POST",
                  headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${token}`,
                  },
                  body: JSON.stringify(report),
                });
                if (res.ok) {
                  const blob = await res.blob();
                  const url = URL.createObjectURL(blob);
                  const a = document.createElement("a");
                  a.href = url;
                  a.download = `Report_case_${caseId}.xlsx`;
                  a.click();
                  URL.revokeObjectURL(url);
                }
              }}
              className="px-3 py-1.5 rounded-lg bg-[#0f6b78] text-white text-xs font-semibold hover:opacity-90"
            >
              {tText(lang, "دانلود گزارش اکسل (Report.xlsx)", "Download Excel (Report.xlsx)")}
            </button>
            <span
              className="px-3 py-1 rounded-full text-xs font-bold"
              style={{
                backgroundColor:
                  report.overall_error_probability === 0
                    ? "var(--color-emerald-bg)"
                    : report.overall_error_probability < 50
                    ? "var(--color-amber-bg)"
                    : "var(--color-terracotta-bg)",
                color:
                  report.overall_error_probability === 0
                    ? "var(--color-emerald)"
                    : report.overall_error_probability < 50
                    ? "var(--color-gold)"
                    : "var(--color-terracotta)",
              }}
            >
              {tText(
                lang,
                `احتمال خطای کلی: ${localizeDigits(report.overall_error_probability, lang)}٪`,
                `Overall Error Probability: ${report.overall_error_probability}%`
              )}
            </span>
          </div>

          {/* Invoice Items Table */}
          <div className="overflow-x-auto">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr style={{ backgroundColor: "var(--color-lapis)", color: "#fff" }}>
                  <th className="p-2.5 text-start">{tText(lang, "ردیف فاکتور", "Inv #")}</th>
                  <th className="p-2.5 text-start">{tText(lang, "کالای فاکتور", "Invoice Item")}</th>
                  <th className="p-2.5 text-start">{tText(lang, "کالای متناظر در Packing List", "Matched PL Item")}</th>
                  <th className="p-2.5 text-start">{tText(lang, "نتیجه / مغایرت", "Finding")}</th>
                  <th className="p-2.5 text-center">{tText(lang, "احتمال خطا", "Error Prob.")}</th>
                </tr>
              </thead>
              <tbody>
                {(report.invoice_items_report || []).map((r: any, idx: number) => {
                  const err = Number(r.error_probability || 0);
                  const badgeBg =
                    err === 0
                      ? "var(--color-emerald-bg)"
                      : err < 50
                      ? "var(--color-amber-bg)"
                      : "var(--color-terracotta-bg)";
                  const badgeFg =
                    err === 0
                      ? "var(--color-emerald)"
                      : err < 50
                      ? "var(--color-gold)"
                      : "var(--color-terracotta)";
                  return (
                    <tr key={idx} className="border-b" style={{ borderColor: "var(--color-border)" }}>
                      <td className="p-2.5 font-bold">{localizeDigits(r.invoice_row, lang)}</td>
                      <td className="p-2.5 font-semibold">{r.invoice_item_name}</td>
                      <td className="p-2.5">{r.matched_pl_item_name || "—"}</td>
                      <td className="p-2.5">{lang === "fa" ? r.discrepancy_fa : r.discrepancy_en}</td>
                      <td className="p-2.5 text-center">
                        <span
                          className="px-2.5 py-0.5 rounded-full font-bold"
                          style={{ backgroundColor: badgeBg, color: badgeFg }}
                        >
                          {localizeDigits(err, lang)}٪
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Missing from Invoice Report */}
          {(report.missing_from_invoice || []).length > 0 && (
            <div
              className="p-4 rounded-xl border space-y-2"
              style={{
                backgroundColor: "var(--color-terracotta-bg)",
                borderColor: "var(--color-terracotta)",
                color: "var(--color-terracotta)",
              }}
            >
              <div className="font-bold text-sm flex items-center gap-2">
                <ShieldAlert className="w-4 h-4" />
                <span>
                  {tText(
                    lang,
                    "گزارش اقلام موجود در PACKING LIST که در فاکتور نیستند:",
                    "Missing Items Report (Present in PACKING LIST but absent in Invoice):"
                  )}
                </span>
              </div>
              <ul className="m-0 ps-5 text-xs space-y-1">
                {report.missing_from_invoice.map((m: any, i: number) => (
                  <li key={i}>{lang === "fa" ? m.message_fa : m.message_en}</li>
                ))}
              </ul>
            </div>
          )}

          {/* User Decision Buttons: Confirm vs Cancel */}
          <div className="flex flex-wrap items-center justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={handleCancelAndFix}
              className="px-5 py-2.5 rounded-xl text-sm font-bold border cursor-pointer inline-flex items-center gap-2"
              style={{
                borderColor: "var(--color-terracotta)",
                color: "var(--color-terracotta)",
                backgroundColor: "transparent",
              }}
            >
              <XCircle className="w-4 h-4" />
              <span>{tText(lang, "Cancel — اصلاح و پیوست فاکتور جدید", "Cancel — Fix & Re-upload Invoice")}</span>
            </button>

            <button
              type="button"
              disabled={confirming}
              onClick={() => void handleConfirm()}
              className="btn-turquoise px-6 py-2.5 text-sm font-bold inline-flex items-center gap-2"
            >
              <CheckCircle2 className="w-4 h-4" />
              <span>
                {confirming
                  ? tText(lang, "در حال ثبت...", "Confirming...")
                  : tText(lang, "تایید و رفتن به مرحله بعد", "Confirm & Proceed to Next Step")}
              </span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
