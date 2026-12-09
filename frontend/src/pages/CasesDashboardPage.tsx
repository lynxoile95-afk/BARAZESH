import React, { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  ArrowUpLeft,
  ArrowUpRight,
  CheckCircle2,
  FilePlus2,
  FolderOpen,
  Lock,
  Search,
  ShieldAlert,
} from "lucide-react";
import { GirihTileFrame, MihrabBanner } from "../components/motifs/IsfahanMotifs";
import { useThemeLanguage } from "../context/ThemeLanguageContext";
import { useAuth } from "../context/AuthContext";
import { ApiError, apiFetch } from "../api/client";
import { formatDate, formatNumber, localizeDigits } from "../i18n/formatters";
import { CASE_STATUS_LABELS, RISK_LEVEL_LABELS, tText } from "../i18n/translations";

interface CaseSummary {
  id: number;
  reference_code: string;
  title: string;
  counterparty: string;
  commodity: string;
  incoterms: string | null;
  currency: string;
  estimated_value: number | null;
  status: string;
  document_count: number;
  discrepancy_count: number;
  risk_score: number;
  risk_level: "low" | "medium" | "high";
  created_at: string;
  updated_at: string;
}

export const CasesDashboardPage: React.FC = () => {
  const { lang } = useThemeLanguage();
  const { user } = useAuth();
  const navigate = useNavigate();

  const [cases, setCases] = useState<CaseSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Filters
  const [searchTerm, setSearchTerm] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [riskFilter, setRiskFilter] = useState("");

  // New Case Modal
  const [modalOpen, setModalOpen] = useState(false);
  const [title, setTitle] = useState("");
  const [counterparty, setCounterparty] = useState("");
  const [commodity, setCommodity] = useState("");
  const [incoterms, setIncoterms] = useState("CFR");
  const [currency, setCurrency] = useState("USD");
  const [estimatedValue, setEstimatedValue] = useState("");
  const [creating, setCreating] = useState(false);

  const isPendingUser = user?.role === "user" && user?.subscription_status !== "approved";

  const fetchCases = useCallback(async () => {
    if (isPendingUser) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setErrorMsg(null);
    try {
      const params = new URLSearchParams();
      if (statusFilter) params.set("status", statusFilter);
      if (riskFilter) params.set("risk_level", riskFilter);
      if (searchTerm.trim()) params.set("q", searchTerm.trim());
      const qs = params.toString() ? `?${params.toString()}` : "";
      const data = await apiFetch<CaseSummary[]>(`/api/cases${qs}`);
      setCases(data);
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.localized(lang) : "Failed to load cases");
    } finally {
      setLoading(false);
    }
  }, [isPendingUser, lang, riskFilter, searchTerm, statusFilter]);

  useEffect(() => {
    fetchCases();
  }, [fetchCases]);

  const handleCreateCase = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !counterparty.trim() || !commodity.trim()) return;
    setCreating(true);
    try {
      const created = await apiFetch<{ id: number }>("/api/cases", {
        method: "POST",
        body: JSON.stringify({
          title: title.trim(),
          counterparty: counterparty.trim(),
          commodity: commodity.trim(),
          incoterms,
          currency,
          estimated_value: estimatedValue ? Number(estimatedValue) : null,
        }),
      });
      setModalOpen(false);
      navigate(`/cases/${created.id}`);
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.localized(lang) : "Could not create case");
    } finally {
      setCreating(false);
    }
  };

  if (isPendingUser) {
    return (
      <GirihTileFrame className="max-w-2xl mx-auto mt-8">
        <div className="p-8 text-center space-y-4">
          <Lock className="w-12 h-12 mx-auto text-[#C9A227]" />
          <h1 className="text-xl font-bold m-0">
            {tText(lang, "اشتراک شما در انتظار تأیید مدیر ZAGROUS است", "Subscription Pending Admin Approval")}
          </h1>
          <p className="text-sm m-0 leading-relaxed" style={{ color: "var(--color-ink-muted)" }}>
            {tText(
              lang,
              "به محض بررسی و تأیید درخواست اشتراک شما توسط مدیر ZAGROUS، دسترسی کامل به ساخت پرونده هوشمند بازرگانی و موتور تطبیق اسناد فعال خواهد شد.",
              "Once a ZAGROUS administrator approves your subscription request, you can create and verify trade cases here."
            )}
          </p>
          <Link to="/account" className="inline-block btn-turquoise px-5 py-2.5 text-sm font-semibold no-underline">
            {tText(lang, "مشاهده وضعیت در حساب من", "Check Status in My Account")}
          </Link>
        </div>
      </GirihTileFrame>
    );
  }

  const highRiskCount = cases.filter((c) => c.risk_level === "high").length;
  const readyCount = cases.filter((c) => c.status === "ready_to_submit").length;
  const totalDiscrepancies = cases.reduce((acc, c) => acc + c.discrepancy_count, 0);

  return (
    <div className="space-y-6">
      <MihrabBanner
        badge={tText(lang, "ZAGROUS BARAZESH • هسته هوشمند تطبیق و ریسک بازرگانی", "ZAGROUS BARAZESH • AI-Powered Trade Verification & Risk Engine")}
        title={tText(lang, "داشبورد پرونده‌های بازرگانی هوشمند ZAGROUS", "ZAGROUS Smart Trade Folder Dashboard")}
        subtitle={tText(
          lang,
          "پایش متمرکز پرونده‌های صادرات و واردات نفت، گاز و پتروشیمی — تشخیص مغایرت بین اسناد پیش از ارسال به بانک و گمرک",
          "Cross-document verification, automated root-cause diagnostics, and customs clearance risk scoring prior to submission"
        )}
        actions={
          <button
            type="button"
            onClick={() => setModalOpen(true)}
            className="btn-turquoise px-4 py-2.5 text-sm font-semibold flex items-center gap-2"
          >
            <FilePlus2 className="w-4 h-4" />
            <span>{tText(lang, "پرونده بازرگانی جدید", "New Trade Case")}</span>
          </button>
        }
      />

      {/* KPI Summary Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="arena-card p-4 border-t-4 border-t-[#0E8C9B]">
          <div className="text-xs font-semibold" style={{ color: "var(--color-ink-muted)" }}>
            {tText(lang, "کل پرونده‌های فعال", "Total Trade Cases")}
          </div>
          <div className="text-2xl font-bold mt-1 text-[#0E8C9B]">
            {localizeDigits(cases.length, lang)}
          </div>
        </div>

        <div className="arena-card p-4 border-t-4 border-t-[#A8452A]">
          <div className="text-xs font-semibold" style={{ color: "var(--color-ink-muted)" }}>
            {tText(lang, "پرونده‌های با ریسک بالا", "High-Risk Cases")}
          </div>
          <div className="text-2xl font-bold mt-1 text-[#A8452A]">
            {localizeDigits(highRiskCount, lang)}
          </div>
        </div>

        <div className="arena-card p-4 border-t-4 border-t-[#C9A227]">
          <div className="text-xs font-semibold" style={{ color: "var(--color-ink-muted)" }}>
            {tText(lang, "مغایرت‌های باز بین‌اسنادی", "Open Cross-Doc Discrepancies")}
          </div>
          <div className="text-2xl font-bold mt-1 text-[#C9A227]">
            {localizeDigits(totalDiscrepancies, lang)}
          </div>
        </div>

        <div className="arena-card p-4 border-t-4 border-t-[#1F7A5C]">
          <div className="text-xs font-semibold" style={{ color: "var(--color-ink-muted)" }}>
            {tText(lang, "آماده ارسال به گمرک / بانک", "Ready to Submit")}
          </div>
          <div className="text-2xl font-bold mt-1 text-[#1F7A5C]">
            {localizeDigits(readyCount, lang)}
          </div>
        </div>
      </div>

      {/* Filter & Search Bar */}
      <div className="arena-card p-4 grid grid-cols-1 md:grid-cols-4 gap-3">
        <div className="md:col-span-2 relative">
          <Search
            className={`w-4 h-4 absolute top-3 ${lang === "fa" ? "right-3.5" : "left-3.5"}`}
            style={{ color: "var(--color-ink-muted)" }}
          />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder={tText(
              lang,
              "جستجوی کد پرونده، نام معامله، کالا یا طرف تجاری...",
              "Search reference code, deal title, commodity, or counterparty..."
            )}
            className="w-full ps-10 pe-3.5 py-2 rounded-lg text-sm border bg-transparent"
            style={{ borderColor: "var(--color-border)" }}
          />
        </div>

        <select
          value={riskFilter}
          onChange={(e) => setRiskFilter(e.target.value)}
          className="px-3 py-2 rounded-lg text-sm border"
          style={{
            borderColor: "var(--color-border)",
            backgroundColor: "var(--color-bg-surface)",
            color: "var(--color-ink)",
          }}
        >
          <option value="">{tText(lang, "همه سطوح ریسک", "All Risk Levels")}</option>
          <option value="high">{tText(lang, "ریسک بالا (۷۰ تا ۱۰۰)", "High Risk (70–100)")}</option>
          <option value="medium">{tText(lang, "ریسک متوسط (۴۰ تا ۶۹)", "Medium Risk (40–69)")}</option>
          <option value="low">{tText(lang, "ریسک کم (۰ تا ۳۹)", "Low Risk (0–39)")}</option>
        </select>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 rounded-lg text-sm border"
          style={{
            borderColor: "var(--color-border)",
            backgroundColor: "var(--color-bg-surface)",
            color: "var(--color-ink)",
          }}
        >
          <option value="">{tText(lang, "همه وضعیت‌های پرونده", "All Case Statuses")}</option>
          {Object.entries(CASE_STATUS_LABELS).map(([k, v]) => (
            <option key={k} value={k}>
              {lang === "fa" ? v.fa : v.en}
            </option>
          ))}
        </select>
      </div>

      {errorMsg && (
        <div
          className="p-4 rounded-xl text-sm flex items-center gap-2"
          style={{ backgroundColor: "var(--color-terracotta-bg)", color: "var(--color-terracotta)" }}
        >
          <ShieldAlert className="w-5 h-5" />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Cases List / Empty State */}
      {loading ? (
        <div className="arena-card p-12 text-center text-sm" style={{ color: "var(--color-ink-muted)" }}>
          {tText(lang, "در حال فراخوانی پرونده‌های بازرگانی...", "Loading trade cases...")}
        </div>
      ) : cases.length === 0 ? (
        <div className="arena-card p-12 text-center space-y-3">
          <FolderOpen className="w-12 h-12 mx-auto text-[#0E8C9B]" />
          <h3 className="text-base font-bold m-0">
            {tText(lang, "هیچ پرونده بازرگانی مطابق با فیلتر فعلی یافت نشد", "No trade cases match the current filter")}
          </h3>
          <p className="text-xs m-0 max-w-md mx-auto" style={{ color: "var(--color-ink-muted)" }}>
            {tText(
              lang,
              "برای شروع تطبیق هوشمند اسناد (Invoice، Packing List، بارنامه، قرارداد و مجوز)، اولین پرونده دیجیتال معامله خود را بسازید.",
              "Create a new Smart Trade Case and upload commercial documents to detect discrepancies and assess customs risk."
            )}
          </p>
          <button
            type="button"
            onClick={() => setModalOpen(true)}
            className="btn-turquoise px-5 py-2.5 text-sm font-semibold inline-flex items-center gap-2"
          >
            <FilePlus2 className="w-4 h-4" />
            <span>{tText(lang, "ساخت پرونده جدید", "Create First Trade Case")}</span>
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {cases.map((tc) => {
            const st = CASE_STATUS_LABELS[tc.status] || { fa: tc.status, en: tc.status };
            const rk = RISK_LEVEL_LABELS[tc.risk_level] || RISK_LEVEL_LABELS.low;
            const ringColor =
              tc.risk_level === "low"
                ? "var(--color-emerald)"
                : tc.risk_level === "medium"
                ? "var(--color-gold)"
                : "var(--color-terracotta)";

            return (
              <Link
                key={tc.id}
                to={`/cases/${tc.id}`}
                className="arena-card p-5 no-underline transition-transform hover:-translate-y-0.5 flex flex-col justify-between gap-4"
                style={{ color: "var(--color-ink)" }}
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2 flex-wrap mb-1.5">
                      <span
                        className="text-xs font-mono font-bold px-2.5 py-0.5 rounded"
                        style={{
                          backgroundColor: "var(--color-bg-elevated)",
                          color: "var(--color-turquoise)",
                          border: "1px solid var(--color-gold-soft)",
                        }}
                      >
                        {tc.reference_code}
                      </span>
                      <span
                        className="text-xs font-semibold px-2.5 py-0.5 rounded-full"
                        style={{
                          backgroundColor:
                            tc.status === "ready_to_submit"
                              ? "var(--color-emerald-bg)"
                              : tc.status === "has_issues"
                              ? "var(--color-terracotta-bg)"
                              : "var(--color-bg-elevated)",
                          color:
                            tc.status === "ready_to_submit"
                              ? "var(--color-emerald)"
                              : tc.status === "has_issues"
                              ? "var(--color-terracotta)"
                              : "var(--color-ink)",
                        }}
                      >
                        {tText(lang, st.fa, st.en)}
                      </span>
                    </div>
                    <h2 className="text-base sm:text-lg font-bold m-0 leading-snug">{tc.title}</h2>
                    <p className="m-0 mt-1 text-xs" style={{ color: "var(--color-ink-muted)" }}>
                      {tText(lang, "طرف تجاری: ", "Counterparty: ")}
                      <strong style={{ color: "var(--color-ink)" }}>{tc.counterparty}</strong>
                      {" • "}
                      {tc.commodity}
                    </p>
                  </div>

                  {/* Compact Risk Score Badge */}
                  <div
                    className="shrink-0 w-16 h-16 rounded-2xl flex flex-col items-center justify-center border-2"
                    style={{ borderColor: ringColor, backgroundColor: "var(--color-bg-elevated)" }}
                  >
                    <span className="text-xl font-bold leading-none" style={{ color: ringColor }}>
                      {localizeDigits(tc.risk_score, lang)}
                    </span>
                    <span className="text-[10px] font-semibold mt-1" style={{ color: ringColor }}>
                      {tText(lang, rk.fa, rk.en)}
                    </span>
                  </div>
                </div>

                <div
                  className="pt-3 border-t flex flex-wrap items-center justify-between gap-2 text-xs"
                  style={{ borderColor: "var(--color-border)", color: "var(--color-ink-muted)" }}
                >
                  <div className="flex items-center gap-3">
                    <span>
                      {localizeDigits(tc.document_count, lang)} {tText(lang, "سند", "doc(s)")}
                    </span>
                    <span>•</span>
                    <span className="inline-flex items-center gap-1">
                      {tc.discrepancy_count > 0 ? (
                        <>
                          <AlertTriangle className="w-3.5 h-3.5 text-[#A8452A]" />
                          <strong className="text-[#A8452A]">
                            {localizeDigits(tc.discrepancy_count, lang)}{" "}
                            {tText(lang, "مغایرت", "discrepancy")}
                          </strong>
                        </>
                      ) : (
                        <>
                          <CheckCircle2 className="w-3.5 h-3.5 text-[#1F7A5C]" />
                          <span className="text-[#1F7A5C] font-semibold">
                            {tText(lang, "منطبق", "Aligned")}
                          </span>
                        </>
                      )}
                    </span>
                    {tc.estimated_value && (
                      <>
                        <span>•</span>
                        <span dir="ltr">
                          {tc.currency} {formatNumber(tc.estimated_value, lang)}
                        </span>
                      </>
                    )}
                  </div>

                  <span className="inline-flex items-center gap-1 font-semibold text-[#0E8C9B]">
                    <span>{formatDate(tc.updated_at, lang)}</span>
                    {lang === "fa" ? (
                      <ArrowUpLeft className="w-3.5 h-3.5" />
                    ) : (
                      <ArrowUpRight className="w-3.5 h-3.5" />
                    )}
                  </span>
                </div>
              </Link>
            );
          })}
        </div>
      )}

      {/* New Trade Case Modal */}
      {modalOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/55 backdrop-blur-xs flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="arena-card max-w-lg w-full overflow-hidden animate-panel-in">
            <div
              className="px-6 py-4 text-white flex items-center justify-between"
              style={{ backgroundColor: "var(--color-lapis)" }}
            >
              <h2 className="text-base font-bold m-0">
                {tText(lang, "تشکیل پرونده هوشمند بازرگانی جدید", "Create New Smart Trade Case")}
              </h2>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="text-white/80 hover:text-white bg-transparent border-0 text-lg cursor-pointer"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleCreateCase} className="p-6 space-y-4">
              <div>
                <label className="block text-sm font-semibold mb-1">
                  {tText(lang, "عنوان معامله / محموله *", "Deal / Shipment Title *")}
                </label>
                <input
                  type="text"
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder={tText(
                    lang,
                    "مثال: صادرات اوره گرانول ۴۶٪ — بندر جبل‌علی",
                    "e.g. Granular Urea 46% Export — Jebel Ali"
                  )}
                  className="w-full px-3.5 py-2 rounded-lg text-sm border bg-transparent"
                  style={{ borderColor: "var(--color-border)" }}
                />
              </div>

              <div>
                <label className="block text-sm font-semibold mb-1">
                  {tText(lang, "طرف تجاری (خریدار / فروشنده) *", "Counterparty *")}
                </label>
                <input
                  type="text"
                  required
                  value={counterparty}
                  onChange={(e) => setCounterparty(e.target.value)}
                  placeholder={tText(lang, "مثال: Al-Noor Gulf Chemicals LLC", "e.g. Al-Noor Gulf Chemicals LLC")}
                  className="w-full px-3.5 py-2 rounded-lg text-sm border bg-transparent"
                  style={{ borderColor: "var(--color-border)" }}
                />
              </div>

              <div>
                <label className="block text-sm font-semibold mb-1">
                  {tText(lang, "نام کالا / فرآورده نفتی یا پتروشیمی *", "Commodity *")}
                </label>
                <input
                  type="text"
                  required
                  value={commodity}
                  onChange={(e) => setCommodity(e.target.value)}
                  placeholder={tText(lang, "مثال: Granular Urea 46% / Methanol Grade AA", "e.g. Granular Urea 46%")}
                  className="w-full px-3.5 py-2 rounded-lg text-sm border bg-transparent"
                  style={{ borderColor: "var(--color-border)" }}
                />
              </div>

              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">Incoterms</label>
                  <select
                    value={incoterms}
                    onChange={(e) => setIncoterms(e.target.value)}
                    className="w-full px-2.5 py-2 rounded-lg text-sm border"
                    style={{
                      borderColor: "var(--color-border)",
                      backgroundColor: "var(--color-bg-surface)",
                      color: "var(--color-ink)",
                    }}
                  >
                    {["CFR", "CIF", "FOB", "DAP", "FCA", "EXW"].map((ic) => (
                      <option key={ic} value={ic}>
                        {ic}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold mb-1">
                    {tText(lang, "ارز", "Currency")}
                  </label>
                  <select
                    value={currency}
                    onChange={(e) => setCurrency(e.target.value)}
                    className="w-full px-2.5 py-2 rounded-lg text-sm border"
                    style={{
                      borderColor: "var(--color-border)",
                      backgroundColor: "var(--color-bg-surface)",
                      color: "var(--color-ink)",
                    }}
                  >
                    {["USD", "EUR", "AED", "CNY"].map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-semibold mb-1">
                    {tText(lang, "ارزش برآوردی", "Est. Value")}
                  </label>
                  <input
                    type="number"
                    dir="ltr"
                    value={estimatedValue}
                    onChange={(e) => setEstimatedValue(e.target.value)}
                    placeholder="112500"
                    className="w-full px-2.5 py-2 rounded-lg text-sm border bg-transparent"
                    style={{ borderColor: "var(--color-border)" }}
                  />
                </div>
              </div>

              <div className="flex items-center justify-end gap-2.5 pt-2">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="px-4 py-2 rounded-lg text-sm border bg-transparent cursor-pointer"
                  style={{ borderColor: "var(--color-border)" }}
                >
                  {tText(lang, "انصراف", "Cancel")}
                </button>
                <button type="submit" disabled={creating} className="btn-turquoise px-5 py-2 text-sm font-semibold">
                  {creating
                    ? tText(lang, "در حال ساخت...", "Creating...")
                    : tText(lang, "ایجاد پرونده و ورود به آپلود اسناد", "Create Case & Upload Docs")}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
