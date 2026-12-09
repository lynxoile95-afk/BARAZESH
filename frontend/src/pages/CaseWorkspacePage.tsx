import React, { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  CalendarClock,
  Check,
  CheckCircle2,
  Download,
  Edit3,
  FileCheck2,
  FileSpreadsheet,
  FileText,
  FlaskConical,
  GitBranch,
  History,
  Save,
  ShieldAlert,
  Sparkles,
  UploadCloud,
  X,
} from "lucide-react";
import {
  GirihTileFrame,
  GoldRosetteDivider,
  MihrabBanner,
  MuqarnasTrim,
  ToranjRiskGauge,
} from "../components/motifs/IsfahanMotifs";
import { useThemeLanguage } from "../context/ThemeLanguageContext";
import { ApiError, apiFetch, buildAuthorizedUrl } from "../api/client";
import { formatDate, localizeDigits } from "../i18n/formatters";
import {
  CASE_STATUS_LABELS,
  DEADLINE_STATUS_LABELS,
  DOC_TYPE_OPTIONS,
  tText,
} from "../i18n/translations";
import { PlInvoiceWizard } from "../components/cases/PlInvoiceWizard";

type WorkspaceTab =
  | "pl_invoice"
  | "extraction"
  | "comparison"
  | "risk"
  | "whatif"
  | "timeline"
  | "actions";

export const CaseWorkspacePage: React.FC = () => {
  const { caseId } = useParams<{ caseId: string }>();
  const { lang } = useThemeLanguage();

  const [caseData, setCaseData] = useState<any | null>(null);
  const [comparison, setComparison] = useState<any | null>(null);
  const [impactNetwork, setImpactNetwork] = useState<any[]>([]);
  const [sampleFiles, setSampleFiles] = useState<Array<{ filename: string; download_url: string; size_kb: string }>>([]);

  const [activeTab, setActiveTab] = useState<WorkspaceTab>("extraction");
  const [selectedDocId, setSelectedDocId] = useState<number | null>(null);
  const [highlightedFieldId, setHighlightedFieldId] = useState<number | null>(null);

  // Upload state
  const [uploadDocType, setUploadDocType] = useState("invoice");
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [bannerMsg, setBannerMsg] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  // Inline Field Edit state
  const [editingFieldId, setEditingFieldId] = useState<number | null>(null);
  const [editingValue, setEditingValue] = useState("");
  const [savingField, setSavingField] = useState(false);

  // What-If Simulator state
  const [whatIfQuery, setWhatIfQuery] = useState("");
  const [ovDocType, setOvDocType] = useState("packing_list");
  const [ovFieldKey, setOvFieldKey] = useState("gross_weight");
  const [ovValue, setOvValue] = useState("25000 kg");
  const [overridesList, setOverridesList] = useState<Array<{ document_type: string; field_key: string; new_value: string }>>([]);
  const [simResult, setSimResult] = useState<any | null>(null);
  const [simLoading, setSimLoading] = useState(false);

  const loadAll = useCallback(async () => {
    if (!caseId) return;
    try {
      const [detail, comp, acts, samples] = await Promise.all([
        apiFetch(`/api/cases/${caseId}`),
        apiFetch(`/api/cases/${caseId}/comparison`),
        apiFetch(`/api/cases/${caseId}/actions`),
        apiFetch(`/api/cases/sample-files`).catch(() => []),
      ]);
      setCaseData(detail);
      setComparison(comp);
      setImpactNetwork(acts.impact_network || []);
      setSampleFiles(samples || []);
      if (detail.documents?.length > 0) {
        setSelectedDocId((prev) =>
          prev && detail.documents.some((d: any) => d.id === prev) ? prev : detail.documents[0].id
        );
      }
    } catch (err) {
      setBannerMsg({
        type: "err",
        text: err instanceof ApiError ? err.localized(lang) : "Failed to load case",
      });
    }
  }, [caseId, lang]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !caseId) return;
    setUploading(true);
    setUploadProgress(25);
    setBannerMsg(null);

    const timer = window.setInterval(() => {
      setUploadProgress((p) => (p < 88 ? p + 18 : p));
    }, 180);

    try {
      const fd = new FormData();
      fd.append("doc_type", uploadDocType);
      fd.append("file", file);
      const res = await apiFetch<{ document: any; case: any }>(`/api/cases/${caseId}/documents`, {
        method: "POST",
        body: fd,
      });
      setUploadProgress(100);
      setSelectedDocId(res.document.id);
      await loadAll();
      setBannerMsg({
        type: "ok",
        text: tText(
          lang,
          `سند «${file.name}» با موفقیت اسکن، استخراج و در جدول تطبیق بازمحاسبه شد.`,
          `Document '${file.name}' scanned, extracted, and cross-checked.`
        ),
      });
    } catch (err) {
      setBannerMsg({
        type: "err",
        text: err instanceof ApiError ? err.localized(lang) : "Upload failed",
      });
    } finally {
      window.clearInterval(timer);
      setUploading(false);
      setTimeout(() => setUploadProgress(0), 600);
      e.target.value = "";
    }
  };

  const handleLoadSamplePack = async () => {
    if (!caseId) return;
    setUploading(true);
    setUploadProgress(40);
    try {
      await apiFetch(`/api/cases/${caseId}/load-sample-pack`, { method: "POST" });
      setUploadProgress(100);
      await loadAll();
      setBannerMsg({
        type: "ok",
        text: tText(
          lang,
          "سه سند تستی استاندارد (Invoice ۲۵٬۰۰۰ کیلوگرم، Packing List ۲۵٬۵۰۰ کیلوگرم و بارنامه ۲۵٬۰۰۰ کیلوگرم) بارگذاری و تطبیق شدند.",
          "Loaded standard test pack (Invoice 25,000 kg, Packing List 25,500 kg & B/L 25,000 kg) and calculated risk."
        ),
      });
    } catch (err) {
      setBannerMsg({ type: "err", text: err instanceof ApiError ? err.localized(lang) : "Error" });
    } finally {
      setUploading(false);
      setTimeout(() => setUploadProgress(0), 500);
    }
  };

  const handleSaveManualField = async (fieldId: number) => {
    setSavingField(true);
    try {
      await apiFetch(`/api/fields/${fieldId}`, {
        method: "PATCH",
        body: JSON.stringify({ value: editingValue }),
      });
      setEditingFieldId(null);
      await loadAll();
      setBannerMsg({
        type: "ok",
        text: tText(
          lang,
          "فیلد به‌صورت دستی اصلاح شد، در لاگ حسابرسی ثبت گردید و امتیاز ریسک پرونده بازمحاسبه شد.",
          "Field manually verified, logged in Audit Trail, and Case Risk Score recalculated."
        ),
      });
    } catch (err) {
      setBannerMsg({ type: "err", text: err instanceof ApiError ? err.localized(lang) : "Save failed" });
    } finally {
      setSavingField(false);
    }
  };

  const handleRunWhatIf = async (applyPermanently = false, customQuery?: string, customOverrides?: any[]) => {
    if (!caseId) return;
    setSimLoading(true);
    setBannerMsg(null);
    try {
      const qToUse = customQuery !== undefined ? customQuery : whatIfQuery;
      const ovToUse = customOverrides !== undefined ? customOverrides : overridesList;
      const res = await apiFetch<{ simulation: any; applied: boolean }>(`/api/cases/${caseId}/whatif`, {
        method: "POST",
        body: JSON.stringify({
          query_text: qToUse.trim() || null,
          overrides: ovToUse,
          apply_permanently: applyPermanently,
        }),
      });
      setSimResult(res.simulation);
      if (applyPermanently) {
        setOverridesList([]);
        await loadAll();
        setBannerMsg({
          type: "ok",
          text: tText(
            lang,
            "سناریوی What-If به صورت دائمی روی فیلدهای پرونده اعمال و در تاریخچه حسابرسی ثبت شد.",
            "What-If scenario permanently applied to case fields and recorded in Audit Log."
          ),
        });
      }
    } catch (err) {
      setBannerMsg({ type: "err", text: err instanceof ApiError ? err.localized(lang) : "Simulation failed" });
    } finally {
      setSimLoading(false);
    }
  };

  const handleQuickApplyAction = async (act: any) => {
    if (!act.target_doc_type || !act.target_field_key || !act.suggested_value) {
      setActiveTab("extraction");
      return;
    }
    await handleRunWhatIf(true, "", [
      {
        document_type: act.target_doc_type,
        field_key: act.target_field_key,
        new_value: act.suggested_value,
      },
    ]);
  };

  const handleDeadlineStatusChange = async (deadlineId: number, status: string) => {
    if (!caseId) return;
    await apiFetch(`/api/cases/${caseId}/timeline/${deadlineId}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
    await loadAll();
  };

  const handleStatusTransition = async (nextStatus: string) => {
    if (!caseId) return;
    await apiFetch(`/api/cases/${caseId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status: nextStatus }),
    });
    await loadAll();
  };

  if (!caseData) {
    return (
      <div className="arena-card p-12 text-center text-sm" style={{ color: "var(--color-ink-muted)" }}>
        {tText(lang, "در حال بارگذاری پرونده هوشمند بازرگانی...", "Loading Smart Trade Folder...")}
      </div>
    );
  }

  const risk = caseData.latest_risk || { total_score: 0, level: "low", breakdown: [] };
  const selectedDoc =
    caseData.documents.find((d: any) => d.id === selectedDocId) || caseData.documents[0] || null;
  const activeFieldObj = selectedDoc?.fields?.find((f: any) => f.id === highlightedFieldId) || null;
  const statusInfo = CASE_STATUS_LABELS[caseData.status] || { fa: caseData.status, en: caseData.status };

  const tabs: Array<{ id: WorkspaceTab; fa: string; en: string; badge?: number; icon: React.ReactNode }> = [
    {
      id: "pl_invoice",
      fa: "تطبیق گام‌به‌گام (PL ↔ فاکتور)",
      en: "Step-by-Step (PL ↔ Invoice)",
      icon: <FileSpreadsheet className="w-4 h-4" />,
    },
    {
      id: "extraction",
      fa: "اسناد و استخراج هوشمند",
      en: "Docs & Extraction",
      badge: caseData.documents.length,
      icon: <FileText className="w-4 h-4" />,
    },
    {
      id: "comparison",
      fa: "جدول تطبیق بین‌اسنادی",
      en: "Comparison Matrix",
      badge: caseData.discrepancies.length,
      icon: <FileSpreadsheet className="w-4 h-4" />,
    },
    {
      id: "risk",
      fa: "ترنج ریسک و ترخیص",
      en: "Risk & Clearance",
      icon: <ShieldAlert className="w-4 h-4" />,
    },
    {
      id: "whatif",
      fa: "شبیه‌ساز What-If",
      en: "What-If Engine",
      icon: <FlaskConical className="w-4 h-4" />,
    },
    {
      id: "timeline",
      fa: "مهلت‌ها (Timeline)",
      en: "Timeline",
      icon: <CalendarClock className="w-4 h-4" />,
    },
    {
      id: "actions",
      fa: "ریشه‌یابی و اقدامات",
      en: "Root Cause & Actions",
      badge: caseData.actions.length,
      icon: <GitBranch className="w-4 h-4" />,
    },
  ];

  return (
    <div className="space-y-6">
      {/* Breadcrumb */}
      <div className="flex items-center justify-between gap-2 text-xs">
        <Link
          to="/cases"
          className="inline-flex items-center gap-1.5 font-semibold text-[#0E8C9B] no-underline hover:underline"
        >
          {lang === "fa" ? <ArrowRight className="w-4 h-4" /> : <ArrowLeft className="w-4 h-4" />}
          <span>{tText(lang, "بازگشت به فهرست پرونده‌های بازرگانی", "Back to Trade Cases")}</span>
        </Link>

        <div className="flex items-center gap-2">
          <span style={{ color: "var(--color-ink-muted)" }}>
            {tText(lang, "تغییر وضعیت پرونده:", "Case Lifecycle:")}
          </span>
          <select
            value={caseData.status}
            onChange={(e) => handleStatusTransition(e.target.value)}
            className="px-2.5 py-1 rounded-lg text-xs font-semibold border"
            style={{
              borderColor: "var(--color-gold)",
              backgroundColor: "var(--color-bg-surface)",
              color: "var(--color-ink)",
            }}
          >
            {Object.entries(CASE_STATUS_LABELS).map(([k, v]) => (
              <option key={k} value={k}>
                {lang === "fa" ? v.fa : v.en}
              </option>
            ))}
          </select>
        </div>
      </div>

      <MihrabBanner
        badge={`${caseData.reference_code} • ${tText(lang, statusInfo.fa, statusInfo.en)}`}
        title={caseData.title}
        subtitle={`${tText(lang, "طرف تجاری:", "Counterparty:")} ${caseData.counterparty}  |  ${tText(
          lang,
          "کالا:",
          "Commodity:"
        )} ${caseData.commodity}  |  Incoterms: ${caseData.incoterms || "—"}`}
        actions={
          <>
            <a
              href={buildAuthorizedUrl(`/api/cases/${caseData.id}/report.pdf?lang=${lang}`)}
              target="_blank"
              rel="noreferrer"
              className="btn-turquoise px-4 py-2.5 text-xs sm:text-sm font-semibold no-underline inline-flex items-center gap-2"
            >
              <Download className="w-4 h-4" />
              <span>
                {tText(
                  lang,
                  "دانلود گزارش نهایی PDF (تم فیروزه‌ای)",
                  "Export Branded PDF Report"
                )}
              </span>
            </a>
            {caseData.status !== "closed" && (
              <button
                type="button"
                onClick={() => handleStatusTransition("closed")}
                className="px-3.5 py-2.5 rounded-lg text-xs font-semibold bg-white/15 hover:bg-white/25 text-white border border-white/25 cursor-pointer inline-flex items-center gap-1.5"
              >
                <FileCheck2 className="w-4 h-4 text-[#C9A227]" />
                <span>{tText(lang, "ارسال نهایی و بستن پرونده", "Submit & Close Case")}</span>
              </button>
            )}
          </>
        }
      />

      {bannerMsg && (
        <div
          role="status"
          className="p-3.5 rounded-xl text-sm flex items-center justify-between gap-3 animate-panel-in"
          style={{
            backgroundColor:
              bannerMsg.type === "ok" ? "var(--color-emerald-bg)" : "var(--color-terracotta-bg)",
            border: `1px solid ${
              bannerMsg.type === "ok" ? "var(--color-emerald)" : "var(--color-terracotta)"
            }`,
            color: bannerMsg.type === "ok" ? "var(--color-emerald)" : "var(--color-terracotta)",
          }}
        >
          <span>{bannerMsg.text}</span>
          <button
            type="button"
            onClick={() => setBannerMsg(null)}
            className="bg-transparent border-0 cursor-pointer font-bold"
          >
            ✕
          </button>
        </div>
      )}

      {/* Workspace Module Sub-Navigation with Muqarnas Scalloped Trim */}
      <div className="arena-card overflow-hidden">
        <div className="flex overflow-x-auto" role="tablist">
          {tabs.map((tb) => {
            const active = activeTab === tb.id;
            return (
              <button
                key={tb.id}
                role="tab"
                aria-selected={active}
                type="button"
                onClick={() => setActiveTab(tb.id)}
                className={`flex items-center gap-2 px-4 py-3.5 text-xs sm:text-sm font-semibold whitespace-nowrap border-0 cursor-pointer transition-colors ${
                  active
                    ? "bg-[#0E8C9B] text-white"
                    : "bg-transparent text-[var(--color-ink-muted)] hover:bg-black/5"
                }`}
              >
                {tb.icon}
                <span>{tText(lang, tb.fa, tb.en)}</span>
                {tb.badge !== undefined && (
                  <span
                    className={`px-1.5 py-0.5 rounded-full text-[11px] font-bold ${
                      active ? "bg-white/25 text-white" : "bg-[var(--color-bg-elevated)] text-[var(--color-ink)]"
                    }`}
                  >
                    {localizeDigits(tb.badge, lang)}
                  </span>
                )}
              </button>
            );
          })}
        </div>
        <MuqarnasTrim />
      </div>

      {/* =================================================================
          TAB 1: UPLOAD, SIDE-BY-SIDE DOCUMENT PREVIEW & EXTRACTED FIELDS
         ================================================================= */}
      {activeTab === "pl_invoice" && caseId && (
        <PlInvoiceWizard
          caseId={caseId}
          lang={lang}
          onRefreshCase={loadAll}
          onProceedNextStep={() => setActiveTab("comparison")}
        />
      )}
      {activeTab === "extraction" && (
        <div className="space-y-6 animate-panel-in">
          {/* Upload Bar & Sample Pack Quick Loader */}
          <div className="arena-card p-5 space-y-4">
            <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
              <div>
                <h2 className="text-base font-bold m-0 flex items-center gap-2">
                  <UploadCloud className="w-5 h-5 text-[#0E8C9B]" />
                  <span>
                    {tText(
                      lang,
                      "آپلود امن اسناد تجاری (PDF / JPG / PNG — حداکثر ۲۰ مگابایت)",
                      "Secure Trade Document Upload (PDF / JPG / PNG — Max 20 MB)"
                    )}
                  </span>
                </h2>
                <p className="text-xs m-0 mt-1" style={{ color: "var(--color-ink-muted)" }}>
                  {tText(
                    lang,
                    "هر سند پس از بررسی امضای باینری و اسکن امنیتی به صورت رمزنگاری‌شده ذخیره و توسط موتور OCR استخراج می‌شود.",
                    "Documents undergo binary signature & security scanning, encrypted storage, and automated field extraction."
                  )}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2.5">
                <select
                  value={uploadDocType}
                  onChange={(e) => setUploadDocType(e.target.value)}
                  className="px-3 py-2 rounded-lg text-xs sm:text-sm font-semibold border"
                  style={{
                    borderColor: "var(--color-border)",
                    backgroundColor: "var(--color-bg-surface)",
                    color: "var(--color-ink)",
                  }}
                >
                  {DOC_TYPE_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {lang === "fa" ? opt.fa : opt.en}
                    </option>
                  ))}
                </select>

                <label className="btn-turquoise px-4 py-2 text-xs sm:text-sm font-semibold inline-flex items-center gap-2 cursor-pointer">
                  <UploadCloud className="w-4 h-4" />
                  <span>{tText(lang, "انتخاب و آپلود سند", "Select & Upload File")}</span>
                  <input
                    type="file"
                    accept=".pdf,.png,.jpg,.jpeg"
                    onChange={handleFileUpload}
                    disabled={uploading}
                    className="hidden"
                  />
                </label>

                <button
                  type="button"
                  onClick={handleLoadSamplePack}
                  disabled={uploading}
                  className="px-3.5 py-2 rounded-lg text-xs font-semibold border cursor-pointer inline-flex items-center gap-1.5"
                  style={{
                    borderColor: "var(--color-gold)",
                    backgroundColor: "var(--color-bg-elevated)",
                    color: "var(--color-ink)",
                  }}
                >
                  <Sparkles className="w-3.5 h-3.5 text-[#C9A227]" />
                  <span>
                    {tText(
                      lang,
                      "بارگذاری خودکار اسناد تستی (۲۵٬۰۰۰ در برابر ۲۵٬۵۰۰ kg)",
                      "Auto-Load Test Pack (25,000 vs 25,500 kg)"
                    )}
                  </span>
                </button>
              </div>
            </div>

            {uploadProgress > 0 && (
              <div className="space-y-1">
                <div className="flex justify-between text-xs font-semibold">
                  <span>
                    {tText(
                      lang,
                      "اسکن امنیتی، استخراج OCR و تطبیق بین‌اسنادی...",
                      "Scanning, OCR extraction & cross-document verification..."
                    )}
                  </span>
                  <span>{localizeDigits(uploadProgress, lang)}%</span>
                </div>
                <div className="h-2 rounded-full overflow-hidden bg-[var(--color-bg-elevated)]">
                  <div
                    className="h-full transition-all duration-200"
                    style={{
                      width: `${uploadProgress}%`,
                      backgroundColor: "var(--color-turquoise-light)",
                    }}
                  />
                </div>
              </div>
            )}

            {/* Downloadable Sample Test PDFs */}
            {sampleFiles.length > 0 && (
              <div className="pt-2 border-t flex flex-wrap items-center gap-2 text-[11px]" style={{ borderColor: "var(--color-border)" }}>
                <span className="font-semibold" style={{ color: "var(--color-ink-muted)" }}>
                  {tText(lang, "دریافت فایل‌های PDF نمونه جهت تست آپلود دستی:", "Sample PDF specimens for manual upload testing:")}
                </span>
                {sampleFiles.map((sf) => (
                  <a
                    key={sf.filename}
                    href={sf.download_url}
                    download
                    className="px-2 py-0.5 rounded border no-underline hover:border-[#0E8C9B]"
                    style={{
                      borderColor: "var(--color-border)",
                      color: "var(--color-turquoise)",
                      backgroundColor: "var(--color-bg-elevated)",
                    }}
                    dir="ltr"
                  >
                    {sf.filename}
                  </a>
                ))}
              </div>
            )}
          </div>

          {/* Document Selector Pills & Side-by-Side Viewer + Extracted Fields */}
          {caseData.documents.length === 0 ? (
            <div className="arena-card p-12 text-center space-y-3">
              <UploadCloud className="w-12 h-12 mx-auto text-[#0E8C9B]" />
              <h3 className="text-base font-bold m-0">
                {tText(lang, "هنوز سندی در این پرونده بارگذاری نشده است", "No documents uploaded in this case yet")}
              </h3>
              <p className="text-xs m-0" style={{ color: "var(--color-ink-muted)" }}>
                {tText(
                  lang,
                  "اسناد Invoice، Packing List و Bill of Lading را بارگذاری کنید یا روی «بارگذاری خودکار اسناد تستی» کلیک نمایید.",
                  "Upload Invoice, Packing List, and Bill of Lading PDFs above, or click 'Auto-Load Test Pack'."
                )}
              </p>
            </div>
          ) : (
            <>
              <div className="flex flex-wrap gap-2">
                {caseData.documents.map((doc: any) => {
                  const isSel = selectedDoc?.id === doc.id;
                  const lowCount = doc.fields.filter((f: any) => f.needs_review && !f.manually_verified).length;
                  return (
                    <button
                      key={doc.id}
                      type="button"
                      onClick={() => {
                        setSelectedDocId(doc.id);
                        setHighlightedFieldId(null);
                      }}
                      className={`px-3.5 py-2 rounded-xl text-xs font-semibold border cursor-pointer flex items-center gap-2 ${
                        isSel
                          ? "bg-[#1B3A8C] text-white border-[#C9A227]"
                          : "arena-card text-[var(--color-ink)]"
                      }`}
                    >
                      <span>{lang === "fa" ? doc.doc_type_label_fa : doc.doc_type_label_en}</span>
                      <span className="opacity-75">({localizeDigits(doc.fields.length, lang)})</span>
                      {lowCount > 0 && (
                        <span className="px-1.5 py-0.5 rounded-full text-[10px] bg-[#C9A227] text-[#14222E] font-bold">
                          ! {localizeDigits(lowCount, lang)}
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>

              {selectedDoc && (
                <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
                  {/* Left/Start: Visual Document Preview with Interactive Bounding Box Overlay */}
                  <div className="lg:col-span-5 arena-card overflow-hidden">
                    <div
                      className="px-4 py-3 text-white flex items-center justify-between text-xs font-semibold"
                      style={{ backgroundColor: "var(--color-lapis)" }}
                    >
                      <span>
                        {tText(lang, "پیش‌نمایش سند و مکان‌یاب فیلد (BBox)", "Document Preview & Field Locator")}
                      </span>
                      <a
                        href={buildAuthorizedUrl(`/api/documents/${selectedDoc.id}/download`)}
                        target="_blank"
                        rel="noreferrer"
                        className="text-[#3CC4CF] underline"
                      >
                        {selectedDoc.original_filename}
                      </a>
                    </div>

                    <div className="p-3 bg-[#E9E2D0] dark:bg-[#091522]">
                      <div className="relative w-full rounded-lg overflow-hidden shadow border border-black/15 bg-white">
                        <img
                          src={buildAuthorizedUrl(
                            `/api/documents/${selectedDoc.id}/preview.png?page=${
                              activeFieldObj?.source_page || 1
                            }`
                          )}
                          alt={selectedDoc.original_filename}
                          className="w-full h-auto block"
                        />

                        {/* Overlay all field bounding boxes; highlight selected/hovered one */}
                        {selectedDoc.fields.map((f: any) => {
                          if (!f.bbox) return null;
                          const isHigh = f.id === highlightedFieldId;
                          return (
                            <div
                              key={f.id}
                              onClick={() => setHighlightedFieldId(f.id)}
                              title={`${lang === "fa" ? f.label_fa : f.label_en}: ${f.value}`}
                              style={{
                                position: "absolute",
                                left: `${f.bbox.x * 100}%`,
                                top: `${f.bbox.y * 100}%`,
                                width: `${f.bbox.width * 100}%`,
                                height: `${Math.max(f.bbox.height * 100, 2.4)}%`,
                                border: isHigh ? "2px solid #A8452A" : "1px solid rgba(14, 140, 155, 0.55)",
                                backgroundColor: isHigh
                                  ? "rgba(201, 162, 39, 0.32)"
                                  : "rgba(14, 140, 155, 0.08)",
                                borderRadius: "3px",
                                cursor: "pointer",
                                transition: "all 0.15s ease",
                              }}
                            />
                          );
                        })}
                      </div>
                      <p className="m-0 mt-2 text-[11px] text-center" style={{ color: "var(--color-ink-muted)" }}>
                        {tText(
                          lang,
                          "روی هر فیلد در جدول روبه‌رو کلیک کنید تا محل دقیق استخراج آن روی تصویر سند مشخص شود.",
                          "Click any extracted field to highlight its exact source bounding box on the document."
                        )}
                      </p>
                    </div>
                  </div>

                  {/* Right/End: Extracted Fields List with Confidence & Inline Manual Edit */}
                  <div className="lg:col-span-7 arena-card overflow-hidden">
                    <div
                      className="px-5 py-3.5 text-white flex items-center justify-between"
                      style={{ backgroundColor: "var(--color-lapis)" }}
                    >
                      <span className="text-sm font-bold">
                        {tText(
                          lang,
                          `فیلدهای استخراج‌شده از ${selectedDoc.doc_type_label_fa}`,
                          `Extracted Fields — ${selectedDoc.doc_type_label_en}`
                        )}
                      </span>
                      <span className="text-xs text-[#3CC4CF]">
                        {tText(lang, "ویرایش دستی = بازمحاسبه خودکار ریسک", "Manual Edit = Auto Recalculate")}
                      </span>
                    </div>

                    <div className="divide-y divide-[var(--color-border)]">
                      {selectedDoc.fields.map((f: any) => {
                        const isEditing = editingFieldId === f.id;
                        const isSelected = highlightedFieldId === f.id;
                        const confPct = Math.round(f.confidence * 100);
                        const lowConf = f.needs_review && !f.manually_verified;

                        return (
                          <div
                            key={f.id}
                            onMouseEnter={() => setHighlightedFieldId(f.id)}
                            onClick={() => setHighlightedFieldId(f.id)}
                            className={`p-3.5 sm:px-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 transition-colors ${
                              isSelected ? "bg-[#0E8C9B]/10" : ""
                            }`}
                          >
                            <div className="space-y-0.5">
                              <div className="flex items-center gap-2 flex-wrap">
                                <span className="text-xs font-bold">
                                  {lang === "fa" ? f.label_fa : f.label_en}
                                </span>
                                <span
                                  className="text-[10px] px-2 py-0.5 rounded-full font-semibold"
                                  style={{
                                    backgroundColor: f.manually_verified
                                      ? "var(--color-emerald-bg)"
                                      : lowConf
                                      ? "var(--color-terracotta-bg)"
                                      : "var(--color-bg-elevated)",
                                    color: f.manually_verified
                                      ? "var(--color-emerald)"
                                      : lowConf
                                      ? "var(--color-terracotta)"
                                      : "var(--color-ink-muted)",
                                  }}
                                >
                                  {f.manually_verified
                                    ? tText(lang, "✓ تأیید دستی کارشناس", "✓ Verified")
                                    : lowConf
                                    ? tText(
                                        lang,
                                        `نیازمند بررسی دستی (${localizeDigits(confPct, lang)}٪)`,
                                        `Needs Review (${confPct}%)`
                                      )
                                    : `${tText(lang, "اطمینان", "Conf")}: ${localizeDigits(confPct, lang)}%`}
                                </span>
                                <span className="text-[10px] opacity-60">
                                  {tText(lang, `صفحه ${localizeDigits(f.source_page, lang)}`, `p.${f.source_page}`)}
                                </span>
                              </div>
                            </div>

                            <div className="flex items-center gap-2">
                              {isEditing ? (
                                <div className="flex items-center gap-1.5" onClick={(e) => e.stopPropagation()}>
                                  <input
                                    type="text"
                                    dir="ltr"
                                    value={editingValue}
                                    onChange={(e) => setEditingValue(e.target.value)}
                                    className="px-2.5 py-1.5 rounded-lg text-xs font-mono border bg-[var(--color-bg-surface)]"
                                    style={{ borderColor: "var(--color-gold)" }}
                                  />
                                  <button
                                    type="button"
                                    disabled={savingField}
                                    onClick={() => handleSaveManualField(f.id)}
                                    className="btn-turquoise px-2.5 py-1.5 text-xs font-semibold inline-flex items-center gap-1"
                                  >
                                    <Save className="w-3.5 h-3.5" />
                                    <span>{tText(lang, "ذخیره", "Save")}</span>
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => setEditingFieldId(null)}
                                    className="p-1.5 rounded border bg-transparent cursor-pointer text-xs"
                                    style={{ borderColor: "var(--color-border)" }}
                                  >
                                    ✕
                                  </button>
                                </div>
                              ) : (
                                <>
                                  <span className="text-sm font-semibold font-mono" dir="ltr">
                                    {f.value}
                                  </span>
                                  <button
                                    type="button"
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      setEditingFieldId(f.id);
                                      setEditingValue(f.value);
                                    }}
                                    className="p-1.5 rounded-lg border bg-transparent hover:border-[#0E8C9B] cursor-pointer"
                                    style={{ borderColor: "var(--color-border)", color: "var(--color-turquoise)" }}
                                    title={tText(lang, "ویرایش دستی و بازمحاسبه", "Manual edit & recalculate")}
                                  >
                                    <Edit3 className="w-3.5 h-3.5" />
                                  </button>
                                </>
                              )}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* =================================================================
          TAB 2: CROSS-DOCUMENT COMPARISON MATRIX
         ================================================================= */}
      {activeTab === "comparison" && comparison && (
        <div className="space-y-5 animate-panel-in">
          <div className="arena-card overflow-hidden">
            <div
              className="px-6 py-4 text-white border-b-2"
              style={{
                backgroundColor: "var(--color-lapis)",
                borderBottomColor: "var(--color-gold)",
              }}
            >
              <h2 className="text-base sm:text-lg font-bold m-0">
                {tText(
                  lang,
                  "جدول تطبیق هوشمند بین‌اسنادی (با تبدیل خودکار واحد تن/کیلوگرم و ارز)",
                  "Cross-Document Consistency Matrix (with Auto Unit & FX Normalization)"
                )}
              </h2>
              <p className="text-xs m-0 mt-1 text-[#DCE7F5]">
                {tText(
                  lang,
                  "سلول‌های سبز زمردی (✓) بیانگر انطباق کامل در محدوده تلرانس Rule Engine و سلول‌های آجری (✗) نشان‌دهنده مغایرت هستند.",
                  "Emerald (✓) indicates alignment within Rule Engine tolerance; Terracotta (✗) highlights cross-document conflict."
                )}
              </p>
            </div>

            {comparison.rows.length === 0 ? (
              <div className="p-10 text-center text-sm" style={{ color: "var(--color-ink-muted)" }}>
                {tText(
                  lang,
                  "برای نمایش جدول تطبیق، حداقل دو سند تجاری در زبانه اسناد بارگذاری کنید.",
                  "Upload at least two trade documents to populate the comparison matrix."
                )}
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-xs sm:text-sm">
                  <thead>
                    <tr
                      className="text-white"
                      style={{
                        backgroundColor: "var(--color-lapis)",
                        borderBottom: "2px solid var(--color-gold)",
                      }}
                    >
                      <th className="py-3.5 px-4 text-start font-bold">
                        {tText(lang, "فیلد استاندارد بازرگانی", "Canonical Field")}
                      </th>
                      {comparison.document_columns.map((col: string) => (
                        <th key={col} className="py-3.5 px-4 text-center font-bold">
                          {lang === "fa"
                            ? comparison.document_labels[col]?.fa
                            : comparison.document_labels[col]?.en}
                        </th>
                      ))}
                      <th className="py-3.5 px-4 text-center font-bold">
                        {tText(lang, "نتیجه تطبیق", "Consistency")}
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--color-border)]">
                    {comparison.rows.map((row: any) => {
                      const isMismatch = row.status === "mismatch";
                      const isMatched = row.status === "matched";
                      return (
                        <tr
                          key={row.field_key}
                          style={{
                            backgroundColor: isMismatch ? "var(--color-terracotta-bg)" : undefined,
                          }}
                        >
                          <td className="py-3 px-4 font-bold">
                            <div>{lang === "fa" ? row.label_fa : row.label_en}</div>
                            {isMismatch && row.diff_percent > 0 && (
                              <div className="text-[11px] text-[#A8452A] font-semibold mt-0.5">
                                {tText(
                                  lang,
                                  `اختلاف: ${localizeDigits(row.diff_percent, lang)}٪`,
                                  `Variance: ${row.diff_percent}%`
                                )}
                              </div>
                            )}
                          </td>

                          {comparison.document_columns.map((col: string) => {
                            const cell = row.cells[col];
                            if (!cell) {
                              return (
                                <td key={col} className="py-3 px-4 text-center opacity-45">
                                  —
                                </td>
                              );
                            }
                            const cellBad = cell.cell_status === "mismatch";
                            return (
                              <td key={col} className="py-3 px-4 text-center">
                                <span
                                  dir="ltr"
                                  className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg font-mono text-xs font-semibold"
                                  style={{
                                    backgroundColor: cellBad
                                      ? "var(--color-terracotta-bg)"
                                      : "var(--color-emerald-bg)",
                                    color: cellBad
                                      ? "var(--color-terracotta)"
                                      : "var(--color-emerald)",
                                    border: `1px solid ${
                                      cellBad ? "var(--color-terracotta)" : "var(--color-emerald)"
                                    }`,
                                  }}
                                >
                                  {cellBad ? <X className="w-3.5 h-3.5" /> : <Check className="w-3.5 h-3.5" />}
                                  <span>{cell.value}</span>
                                </span>
                              </td>
                            );
                          })}

                          <td className="py-3 px-4 text-center">
                            {isMatched ? (
                              <span
                                className="inline-flex items-center gap-1 px-3 py-1 rounded-full text-xs font-bold"
                                style={{
                                  backgroundColor: "var(--color-emerald-bg)",
                                  color: "var(--color-emerald)",
                                }}
                              >
                                <Check className="w-4 h-4" />
                                <span>{tText(lang, "مطابق", "Matched")}</span>
                              </span>
                            ) : isMismatch ? (
                              <span
                                className="inline-flex items-center gap-1 px-3 py-1 rounded-full text-xs font-bold"
                                style={{
                                  backgroundColor: "var(--color-terracotta-bg)",
                                  color: "var(--color-terracotta)",
                                }}
                              >
                                <X className="w-4 h-4" />
                                <span>{tText(lang, "مغایرت", "Discrepancy")}</span>
                              </span>
                            ) : (
                              <span className="text-xs opacity-65">
                                {tText(lang, "تک‌منبع", "Single Doc")}
                              </span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* =================================================================
          TAB 3: TORANJ RISK GAUGE, BREAKDOWN & CUSTOMS CLEARANCE WARNING
         ================================================================= */}
      {activeTab === "risk" && (
        <div className="space-y-6 animate-panel-in">
          {/* Customs Clearance High-Impact Warning Banner */}
          <div
            className="arena-card p-5 border-s-4 flex items-start gap-3.5"
            style={{
              borderInlineStartColor:
                risk.level === "low"
                  ? "var(--color-emerald)"
                  : risk.level === "medium"
                  ? "var(--color-gold)"
                  : "var(--color-terracotta)",
            }}
          >
            <AlertTriangle
              className="w-7 h-7 shrink-0 mt-0.5"
              style={{
                color:
                  risk.level === "low"
                    ? "var(--color-emerald)"
                    : risk.level === "medium"
                    ? "var(--color-gold)"
                    : "var(--color-terracotta)",
              }}
            />
            <div className="space-y-1">
              <h3 className="text-sm sm:text-base font-bold m-0">
                {tText(
                  lang,
                  "ارزیابی پیامد ارسال پرونده و ترخیص گمرکی کالا",
                  "Pre-Submission Customs Clearance & LC Impact Assessment"
                )}
              </h3>
              <p className="m-0 text-sm leading-relaxed">
                {localizeDigits(
                  lang === "fa" ? risk.clearance_warning_fa : risk.clearance_warning_en,
                  lang
                )}
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
            {/* Toranj Medallion Gauge */}
            <div className="lg:col-span-5">
              <GirihTileFrame>
                <div className="p-6 text-center space-y-3">
                  <h3 className="text-base font-bold m-0">
                    {tText(lang, "ترنج امتیاز ریسک پرونده", "Toranj Trade Risk Medallion")}
                  </h3>
                  <ToranjRiskGauge score={risk.total_score} level={risk.level} lang={lang} size={230} />
                  <p className="text-xs m-0 leading-relaxed" style={{ color: "var(--color-ink-muted)" }}>
                    {localizeDigits(lang === "fa" ? risk.explanation_fa : risk.explanation_en, lang)}
                  </p>
                </div>
              </GirihTileFrame>
            </div>

            {/* Factor Breakdown */}
            <div className="lg:col-span-7 arena-card p-6 space-y-4">
              <h3 className="text-base font-bold m-0">
                {tText(lang, "چرا این امتیاز؟ (تفکیک عوامل مؤثر بر ریسک)", "Why This Score? (Risk Driver Breakdown)")}
              </h3>

              {(!risk.breakdown || risk.breakdown.length === 0) ? (
                <div
                  className="p-6 rounded-xl text-sm font-semibold flex items-center gap-2.5"
                  style={{ backgroundColor: "var(--color-emerald-bg)", color: "var(--color-emerald)" }}
                >
                  <CheckCircle2 className="w-5 h-5" />
                  <span>
                    {tText(
                      lang,
                      "هیچ عامل ریسک فعالی در این پرونده شناسایی نشد (امتیاز ۰ از ۱۰۰).",
                      "Zero risk factors detected across uploaded documents (0 / 100)."
                    )}
                  </span>
                </div>
              ) : (
                <div className="space-y-3">
                  {risk.breakdown.map((item: any, i: number) => (
                    <div
                      key={i}
                      className="p-3.5 rounded-xl border"
                      style={{
                        borderColor: "var(--color-border)",
                        backgroundColor: "var(--color-bg-elevated)",
                      }}
                    >
                      <div className="flex items-center justify-between gap-2 mb-1">
                        <span className="font-bold text-sm">
                          {lang === "fa" ? item.label_fa : item.label_en}
                        </span>
                        <span
                          className="px-2.5 py-0.5 rounded-full text-xs font-bold"
                          style={{
                            backgroundColor:
                              item.severity === "critical"
                                ? "var(--color-terracotta-bg)"
                                : "var(--color-amber-bg)",
                            color:
                              item.severity === "critical"
                                ? "var(--color-terracotta)"
                                : "var(--color-gold)",
                          }}
                        >
                          +{localizeDigits(item.points, lang)}
                        </span>
                      </div>
                      <p className="m-0 text-xs leading-relaxed" style={{ color: "var(--color-ink-muted)" }}>
                        {localizeDigits(lang === "fa" ? item.detail_fa : item.detail_en, lang)}
                      </p>
                    </div>
                  ))}
                </div>
              )}

              <div className="pt-2 flex justify-end">
                <button
                  type="button"
                  onClick={() => setActiveTab("whatif")}
                  className="btn-turquoise px-4 py-2 text-xs font-semibold inline-flex items-center gap-2"
                >
                  <FlaskConical className="w-4 h-4" />
                  <span>
                    {tText(
                      lang,
                      "شبیه‌سازی کاهش ریسک در پنل What-If",
                      "Simulate Risk Reduction in What-If Engine"
                    )}
                  </span>
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* =================================================================
          TAB 4: WHAT-IF INTERACTIVE & NATURAL LANGUAGE SIMULATOR
         ================================================================= */}
      {activeTab === "whatif" && (
        <div className="space-y-6 animate-panel-in">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* Simulator Inputs */}
            <div className="lg:col-span-6 arena-card p-6 space-y-5">
              <div>
                <h2 className="text-base font-bold m-0 flex items-center gap-2">
                  <FlaskConical className="w-5 h-5 text-[#0E8C9B]" />
                  <span>
                    {tText(
                      lang,
                      "موتور شبیه‌ساز What-If (بدون تغییر دائمی داده)",
                      "Non-Destructive What-If Risk Simulator"
                    )}
                  </span>
                </h2>
                <p className="text-xs m-0 mt-1" style={{ color: "var(--color-ink-muted)" }}>
                  {tText(
                    lang,
                    "پرسش خود را به زبان طبیعی بنویسید یا مقدار جدید فیلد را انتخاب کنید. تا زمانی که دکمه «اعمال دائمی» را نزنید، داده‌های پرونده تغییر نمی‌کنند.",
                    "Ask a natural-language question or test field overrides without altering saved data until you click 'Apply Changes'."
                  )}
                </p>
              </div>

              {/* Natural Language Query */}
              <div className="space-y-2">
                <label className="block text-xs font-bold">
                  {tText(lang, "۱. پرسش به زبان طبیعی (فارسی یا انگلیسی):", "1. Natural-Language Scenario Query:")}
                </label>
                <textarea
                  rows={2}
                  value={whatIfQuery}
                  onChange={(e) => setWhatIfQuery(e.target.value)}
                  placeholder={tText(
                    lang,
                    "مثال: اگر وزن Packing List اصلاح شود چه می‌شود؟",
                    "e.g. What if Packing List gross weight is corrected to 25000 kg?"
                  )}
                  className="w-full px-3.5 py-2.5 rounded-lg text-sm border bg-transparent"
                  style={{ borderColor: "var(--color-border)" }}
                />
                <div className="flex flex-wrap gap-1.5">
                  {[
                    {
                      fa: "اگر وزن Packing List اصلاح شود چه می‌شود؟",
                      en: "What if Packing List weight is corrected?",
                    },
                    {
                      fa: "اگر کد تعرفه (HS Code) اصلاح شود چه می‌شود؟",
                      en: "What if HS Code is aligned across documents?",
                    },
                    {
                      fa: "اگر همه مغایرت‌ها اصلاح شوند چه می‌شود؟",
                      en: "What if all discrepancies are fixed?",
                    },
                  ].map((sample, idx) => (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => {
                        const q = lang === "fa" ? sample.fa : sample.en;
                        setWhatIfQuery(q);
                        handleRunWhatIf(false, q, []);
                      }}
                      className="text-[11px] px-2.5 py-1 rounded-full border cursor-pointer hover:border-[#0E8C9B]"
                      style={{
                        borderColor: "var(--color-border)",
                        backgroundColor: "var(--color-bg-elevated)",
                        color: "var(--color-ink)",
                      }}
                    >
                      {lang === "fa" ? sample.fa : sample.en}
                    </button>
                  ))}
                </div>
              </div>

              <GoldRosetteDivider className="my-2" />

              {/* Interactive Structured Field Override Builder */}
              <div className="space-y-2.5">
                <label className="block text-xs font-bold">
                  {tText(lang, "۲. یا تغییر تعاملی مقدار فیلد مشخص:", "2. Or Add Interactive Field Override:")}
                </label>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                  <select
                    value={ovDocType}
                    onChange={(e) => setOvDocType(e.target.value)}
                    className="px-2.5 py-2 rounded-lg text-xs border"
                    style={{
                      borderColor: "var(--color-border)",
                      backgroundColor: "var(--color-bg-surface)",
                      color: "var(--color-ink)",
                    }}
                  >
                    {DOC_TYPE_OPTIONS.map((o) => (
                      <option key={o.value} value={o.value}>
                        {lang === "fa" ? o.fa : o.en}
                      </option>
                    ))}
                  </select>

                  <select
                    value={ovFieldKey}
                    onChange={(e) => setOvFieldKey(e.target.value)}
                    className="px-2.5 py-2 rounded-lg text-xs border"
                    style={{
                      borderColor: "var(--color-border)",
                      backgroundColor: "var(--color-bg-surface)",
                      color: "var(--color-ink)",
                    }}
                  >
                    <option value="gross_weight">{tText(lang, "وزن ناخالص", "Gross Weight")}</option>
                    <option value="net_weight">{tText(lang, "وزن خالص", "Net Weight")}</option>
                    <option value="hs_code">{tText(lang, "کد تعرفه (HS Code)", "HS Code")}</option>
                    <option value="total_value">{tText(lang, "ارزش کل", "Total Value")}</option>
                    <option value="incoterms">Incoterms</option>
                    <option value="port_of_discharge">{tText(lang, "بندر مقصد", "Port of Discharge")}</option>
                  </select>

                  <div className="flex gap-1.5">
                    <input
                      type="text"
                      dir="ltr"
                      value={ovValue}
                      onChange={(e) => setOvValue(e.target.value)}
                      placeholder="25000 kg"
                      className="w-full px-2.5 py-2 rounded-lg text-xs border bg-transparent font-mono"
                      style={{ borderColor: "var(--color-border)" }}
                    />
                    <button
                      type="button"
                      onClick={() => {
                        if (!ovValue.trim()) return;
                        setOverridesList((prev) => [
                          ...prev.filter(
                            (x) => !(x.document_type === ovDocType && x.field_key === ovFieldKey)
                          ),
                          { document_type: ovDocType, field_key: ovFieldKey, new_value: ovValue.trim() },
                        ]);
                      }}
                      className="px-3 py-2 rounded-lg text-xs font-bold border cursor-pointer shrink-0"
                      style={{ borderColor: "var(--color-turquoise)", color: "var(--color-turquoise)" }}
                    >
                      +
                    </button>
                  </div>
                </div>

                {overridesList.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {overridesList.map((ov, i) => (
                      <span
                        key={i}
                        className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-mono"
                        style={{
                          backgroundColor: "var(--color-bg-elevated)",
                          border: "1px solid var(--color-gold)",
                        }}
                      >
                        <span>
                          {ov.document_type}.{ov.field_key} = {ov.new_value}
                        </span>
                        <button
                          type="button"
                          onClick={() => setOverridesList((l) => l.filter((_, idx) => idx !== i))}
                          className="bg-transparent border-0 cursor-pointer text-[#A8452A] font-bold"
                        >
                          ✕
                        </button>
                      </span>
                    ))}
                  </div>
                )}
              </div>

              <button
                type="button"
                disabled={simLoading}
                onClick={() => handleRunWhatIf(false)}
                className="w-full py-3 px-4 text-sm font-semibold btn-turquoise"
              >
                {simLoading
                  ? tText(lang, "در حال اجرای شبیه‌سازی...", "Simulating...")
                  : tText(lang, "اجرای شبیه‌سازی What-If", "Run What-If Simulation")}
              </button>
            </div>

            {/* Simulation Output Card */}
            <div className="lg:col-span-6 arena-card p-6 flex flex-col justify-between">
              {!simResult ? (
                <div className="my-auto text-center py-12 space-y-2" style={{ color: "var(--color-ink-muted)" }}>
                  <FlaskConical className="w-10 h-10 mx-auto text-[#0E8C9B] opacity-75" />
                  <p className="text-sm font-semibold m-0">
                    {tText(
                      lang,
                      "یک پرسش نمونه را انتخاب کنید یا تغییر دلخواه را شبیه‌سازی نمایید",
                      "Select a sample query or run an override simulation to preview score impact"
                    )}
                  </p>
                </div>
              ) : (
                <div className="space-y-4 animate-panel-in">
                  <div className="grid grid-cols-3 gap-3 text-center">
                    <div className="p-3.5 rounded-xl" style={{ backgroundColor: "var(--color-bg-elevated)" }}>
                      <div className="text-xs" style={{ color: "var(--color-ink-muted)" }}>
                        {tText(lang, "امتیاز فعلی", "Current Score")}
                      </div>
                      <div className="text-2xl font-bold mt-1 text-[#A8452A]">
                        {localizeDigits(simResult.previous_score, lang)}
                      </div>
                    </div>

                    <div className="p-3.5 rounded-xl border-2 border-[#0E8C9B]" style={{ backgroundColor: "var(--color-bg-elevated)" }}>
                      <div className="text-xs font-semibold text-[#0E8C9B]">
                        {tText(lang, "امتیاز شبیه‌سازی‌شده", "Simulated Score")}
                      </div>
                      <div className="text-2xl font-bold mt-1 text-[#1F7A5C]">
                        {localizeDigits(simResult.simulated_score, lang)}
                      </div>
                    </div>

                    <div className="p-3.5 rounded-xl" style={{ backgroundColor: "var(--color-emerald-bg)" }}>
                      <div className="text-xs font-semibold text-[#1F7A5C]">
                        {tText(lang, "مغایرت‌های حل‌شده", "Resolved")}
                      </div>
                      <div className="text-2xl font-bold mt-1 text-[#1F7A5C]">
                        {localizeDigits(simResult.resolved_count, lang)}
                      </div>
                    </div>
                  </div>

                  <div
                    className="p-3.5 rounded-xl text-sm font-semibold"
                    style={{ backgroundColor: "var(--color-bg-elevated)" }}
                  >
                    {localizeDigits(lang === "fa" ? simResult.summary_fa : simResult.summary_en, lang)}
                  </div>

                  {simResult.interpreted_overrides?.length > 0 && (
                    <div className="text-xs space-y-1">
                      <div className="font-bold">
                        {tText(lang, "تغییرات شبیه‌سازی‌شده:", "Simulated Field Changes:")}
                      </div>
                      {simResult.interpreted_overrides.map((ov: any, idx: number) => (
                        <div key={idx} className="font-mono opacity-85" dir="ltr">
                          • {ov.document_type} → {ov.field_key}: <strong>{ov.new_value}</strong>
                        </div>
                      ))}
                    </div>
                  )}

                  {simResult.remaining_discrepancies?.length > 0 && (
                    <div className="text-xs space-y-1.5">
                      <div className="font-bold text-[#A8452A]">
                        {tText(
                          lang,
                          `مغایرت‌های باقی‌مانده (${localizeDigits(simResult.remaining_count, lang)}):`,
                          `Remaining Discrepancies (${simResult.remaining_count}):`
                        )}
                      </div>
                      {simResult.remaining_discrepancies.map((rem: any, idx: number) => (
                        <div key={idx} className="p-2 rounded bg-[var(--color-terracotta-bg)] text-[#A8452A]">
                          {lang === "fa" ? rem.title_fa : rem.title_en} (+
                          {localizeDigits(rem.risk_points, lang)})
                        </div>
                      ))}
                    </div>
                  )}

                  {simResult.interpreted_overrides?.length > 0 && (
                    <button
                      type="button"
                      disabled={simLoading}
                      onClick={() => handleRunWhatIf(true, whatIfQuery, simResult.interpreted_overrides)}
                      className="w-full py-2.5 px-4 rounded-lg text-sm font-bold text-white cursor-pointer border-0"
                      style={{ backgroundColor: "var(--color-emerald)" }}
                    >
                      {tText(
                        lang,
                        "✓ اعمال دائمی این اصلاحات روی پرونده و ثبت در AuditLog",
                        "✓ Apply Changes Permanently to Case"
                      )}
                    </button>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* =================================================================
          TAB 5: SMART DEADLINE TIMELINE (6 STAGES + 7/3/1 DAY ALERTS)
         ================================================================= */}
      {activeTab === "timeline" && (
        <div className="arena-card p-6 space-y-5 animate-panel-in">
          <div>
            <h2 className="text-base sm:text-lg font-bold m-0">
              {tText(
                lang,
                "موتور هوشمند مهلت‌ها و مراحل زنجیره ترخیص (Smart Deadline Timeline)",
                "Smart Trade & Customs Clearance Timeline"
              )}
            </h2>
            <p className="text-xs m-0 mt-1" style={{ color: "var(--color-ink-muted)" }}>
              {tText(
                lang,
                "هشدار خودکار درون‌برنامه‌ای و ایمیلی در بازه‌های ۷، ۳ و ۱ روز مانده به سررسید هر مرحله فعال می‌شود.",
                "Automated in-app and email alerts trigger at 7, 3, and 1 day(s) remaining before each trade milestone."
              )}
            </p>
          </div>

          <div className="space-y-3.5">
            {caseData.deadlines.map((dl: any) => {
              const stLbl = DEADLINE_STATUS_LABELS[dl.status] || DEADLINE_STATUS_LABELS.pending;
              const isDone = dl.status === "completed";
              const isWarn = dl.status === "approaching" || dl.status === "has_issue";
              return (
                <div
                  key={dl.id}
                  className="p-4 rounded-xl border flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                  style={{
                    borderColor: isWarn ? "var(--color-gold)" : "var(--color-border)",
                    backgroundColor: isDone
                      ? "var(--color-emerald-bg)"
                      : isWarn
                      ? "var(--color-amber-bg)"
                      : "var(--color-bg-elevated)",
                  }}
                >
                  <div className="flex items-center gap-3.5">
                    <div
                      className="w-9 h-9 rounded-full flex items-center justify-center font-bold text-sm shrink-0 text-white"
                      style={{
                        backgroundColor: isDone
                          ? "var(--color-emerald)"
                          : isWarn
                          ? "var(--color-terracotta)"
                          : "var(--color-lapis)",
                      }}
                    >
                      {localizeDigits(dl.stage_order, lang)}
                    </div>
                    <div>
                      <div className="font-bold text-sm">
                        {lang === "fa" ? dl.title_fa : dl.title_en}
                      </div>
                      <div className="text-xs mt-0.5" style={{ color: "var(--color-ink-muted)" }}>
                        {tText(lang, "سررسید: ", "Due Date: ")}
                        <strong>{formatDate(dl.due_date, lang)}</strong>
                        {" • "}
                        {dl.days_remaining >= 0
                          ? tText(
                              lang,
                              `${localizeDigits(dl.days_remaining, lang)} روز مانده`,
                              `${dl.days_remaining} day(s) left`
                            )
                          : tText(
                              lang,
                              `${localizeDigits(Math.abs(dl.days_remaining), lang)} روز گذشته`,
                              `${Math.abs(dl.days_remaining)} day(s) ago`
                            )}
                        {dl.alert_level && !isDone && (
                          <span className="ms-2 px-2 py-0.5 rounded bg-[#A8452A] text-white text-[10px] font-bold">
                            {tText(lang, `هشدار ${dl.alert_level}`, `Alert ${dl.alert_level}`)}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-[var(--color-bg-surface)]">
                      {tText(lang, stLbl.fa, stLbl.en)}
                    </span>
                    <select
                      value={dl.status}
                      onChange={(e) => handleDeadlineStatusChange(dl.id, e.target.value)}
                      className="px-2.5 py-1 rounded-lg text-xs border"
                      style={{
                        borderColor: "var(--color-border)",
                        backgroundColor: "var(--color-bg-surface)",
                        color: "var(--color-ink)",
                      }}
                    >
                      {Object.entries(DEADLINE_STATUS_LABELS).map(([k, v]) => (
                        <option key={k} value={k}>
                          {lang === "fa" ? v.fa : v.en}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* =================================================================
          TAB 6: ROOT CAUSE IMPACT NETWORK, ACTION PRIORITY & AUDIT TRAIL
         ================================================================= */}
      {activeTab === "actions" && (
        <div className="space-y-6 animate-panel-in">
          {/* Root Cause Impact Network */}
          {impactNetwork.length > 0 && (
            <div className="arena-card p-6 space-y-4">
              <h2 className="text-base font-bold m-0 flex items-center gap-2">
                <GitBranch className="w-5 h-5 text-[#0E8C9B]" />
                <span>
                  {tText(
                    lang,
                    "شبکه اثرگذاری ریشه‌ای (Root Cause Impact Network)",
                    "Root Cause & Ripple Impact Network"
                  )}
                </span>
              </h2>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {impactNetwork.map((node: any, idx: number) => (
                  <div
                    key={idx}
                    className="p-4 rounded-xl border-s-4"
                    style={{
                      backgroundColor: "var(--color-bg-elevated)",
                      borderInlineStartColor: "var(--color-turquoise)",
                    }}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-sm">
                        {tText(lang, "سند منشأ خطا: ", "Root Source: ")}
                        {lang === "fa" ? node.root_document_label_fa : node.root_document_label_en}
                      </span>
                      <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-[#1F7A5C] text-white">
                        -{localizeDigits(node.total_risk_reduction, lang)}{" "}
                        {tText(lang, "واحد ریسک", "pts")}
                      </span>
                    </div>
                    <p className="m-0 mt-1.5 text-xs" style={{ color: "var(--color-ink-muted)" }}>
                      {tText(
                        lang,
                        `اصلاح این سند هم‌زمان ${localizeDigits(
                          node.discrepancies_resolved_count,
                          lang
                        )} مغایرت را در اسناد (${node.downstream_documents.join("، ")}) برطرف می‌کند.`,
                        `Fixing this document resolves ${node.discrepancies_resolved_count} conflict(s) across (${node.downstream_documents.join(", ")}).`
                      )}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Prioritized Corrective Actions */}
          <div className="arena-card p-6 space-y-4">
            <h2 className="text-base font-bold m-0">
              {tText(
                lang,
                "اولویت‌بندی اقدامات اصلاحی (بر اساس بیشترین کاهش ریسک)",
                "Prioritized Corrective Actions (Ranked by Highest Risk Reduction)"
              )}
            </h2>

            {caseData.actions.length === 0 ? (
              <div
                className="p-6 rounded-xl text-sm font-semibold flex items-center gap-2"
                style={{ backgroundColor: "var(--color-emerald-bg)", color: "var(--color-emerald)" }}
              >
                <CheckCircle2 className="w-5 h-5" />
                <span>
                  {tText(
                    lang,
                    "هیچ اقدام اصلاحی بازی باقی نمانده است؛ پرونده در وضعیت مطلوب قرار دارد.",
                    "All corrective actions resolved! Case is ready for submission."
                  )}
                </span>
              </div>
            ) : (
              <div className="space-y-3">
                {caseData.actions.map((act: any) => (
                  <div
                    key={act.id}
                    className="p-4 rounded-xl border flex flex-col md:flex-row md:items-center justify-between gap-4"
                    style={{
                      borderColor: "var(--color-border)",
                      backgroundColor: "var(--color-bg-elevated)",
                    }}
                  >
                    <div className="space-y-1">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span
                          className="w-6 h-6 rounded-full inline-flex items-center justify-center text-xs font-bold text-white"
                          style={{ backgroundColor: "var(--color-gold)" }}
                        >
                          {localizeDigits(act.priority_rank, lang)}
                        </span>
                        <span className="font-bold text-sm">
                          {lang === "fa" ? act.title_fa : act.title_en}
                        </span>
                        <span className="px-2 py-0.5 rounded-full text-xs font-bold bg-[#1F7A5C]/15 text-[#1F7A5C]">
                          {tText(
                            lang,
                            `کاهش ریسک: ${localizeDigits(act.risk_reduction, lang)}-`,
                            `-${act.risk_reduction} Risk Pts`
                          )}
                        </span>
                      </div>
                      <p className="m-0 text-xs leading-relaxed" style={{ color: "var(--color-ink-muted)" }}>
                        {localizeDigits(lang === "fa" ? act.description_fa : act.description_en, lang)}
                      </p>
                      <div className="text-[11px] pt-1">
                        <strong>{tText(lang, "اسناد تحت‌تأثیر: ", "Affected Documents: ")}</strong>
                        {act.affected_documents.join(" • ")}
                      </div>
                    </div>

                    {act.suggested_value && (
                      <button
                        type="button"
                        onClick={() => handleQuickApplyAction(act)}
                        className="btn-turquoise px-3.5 py-2 text-xs font-semibold shrink-0"
                      >
                        {tText(
                          lang,
                          `اصلاح سریع به ${act.suggested_value}`,
                          `Quick Fix to ${act.suggested_value}`
                        )}
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Case Audit Trail */}
          <div className="arena-card p-6 space-y-3">
            <h2 className="text-base font-bold m-0 flex items-center gap-2">
              <History className="w-5 h-5 text-[#C9A227]" />
              <span>
                {tText(
                  lang,
                  "لاگ حسابرسی تغییرات پرونده (Audit Log)",
                  "Case Verification Audit Trail"
                )}
              </span>
            </h2>
            <div className="divide-y divide-[var(--color-border)] text-xs">
              {caseData.audit_logs.map((log: any) => (
                <div key={log.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-bold text-[#0E8C9B]">{log.action}</span>
                    {log.field_name && <span className="mx-1.5 font-mono">({log.field_name})</span>}
                    {log.old_value && (
                      <span className="mx-1 text-[#A8452A] line-through font-mono">{log.old_value}</span>
                    )}
                    {log.new_value && (
                      <span className="mx-1 text-[#1F7A5C] font-semibold font-mono">→ {log.new_value}</span>
                    )}
                  </div>
                  <div style={{ color: "var(--color-ink-muted)" }}>
                    {log.actor_email} • {formatDate(log.created_at, lang, true)}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
