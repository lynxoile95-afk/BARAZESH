import React, { useCallback, useEffect, useState } from "react";
import { MessageSquarePlus, Send, UserCheck } from "lucide-react";
import { MihrabBanner } from "../components/motifs/IsfahanMotifs";
import { useThemeLanguage } from "../context/ThemeLanguageContext";
import { useAuth } from "../context/AuthContext";
import { ApiError, apiFetch } from "../api/client";
import { formatDate, localizeDigits } from "../i18n/formatters";
import { CONSULTATION_STATUS_LABELS, SECTOR_LABELS, tText } from "../i18n/translations";

export const ConsultationsPage: React.FC = () => {
  const { lang } = useThemeLanguage();
  const { user, refreshMe } = useAuth();

  const isAdvisorOrAdmin = user?.role === "advisor" || user?.role === "admin";
  const [items, setItems] = useState<any[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [msg, setMsg] = useState<string | null>(null);

  // User request form
  const [sector, setSector] = useState(user?.activity_sector || "petrochemical");
  const [topic, setTopic] = useState("");
  const [details, setDetails] = useState("");
  const [submitting, setSubmitting] = useState(false);

  // Advisor reply state
  const [replyingId, setReplyingId] = useState<number | null>(null);
  const [replyText, setReplyText] = useState("");
  const [replyStatus, setReplyStatus] = useState<"in_review" | "answered">("answered");

  const loadConsultations = useCallback(async () => {
    const qs = statusFilter ? `?status=${statusFilter}` : "";
    const data = await apiFetch<any[]>(`/api/consultations${qs}`);
    setItems(data);
  }, [statusFilter]);

  useEffect(() => {
    loadConsultations();
  }, [loadConsultations]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!topic.trim()) return;
    setSubmitting(true);
    setMsg(null);
    try {
      await apiFetch("/api/consultations", {
        method: "POST",
        body: JSON.stringify({ sector, topic: topic.trim(), details: details.trim() }),
      });
      setTopic("");
      setDetails("");
      await loadConsultations();
      await refreshMe();
      setMsg(
        tText(
          lang,
          "درخواست مشاوره شما ثبت و به کارتابل مشاوران تخصصی ZAGROUS ارسال شد.",
          "Your consultation request has been submitted to ZAGROUS Advisors."
        )
      );
    } catch (err) {
      setMsg(err instanceof ApiError ? err.localized(lang) : "Failed");
    } finally {
      setSubmitting(false);
    }
  };

  const handleAdvisorRespond = async (id: number) => {
    if (!replyText.trim()) return;
    setSubmitting(true);
    try {
      await apiFetch(`/api/consultations/${id}/respond`, {
        method: "POST",
        body: JSON.stringify({
          status: replyStatus,
          advisor_response: replyText.trim(),
        }),
      });
      setReplyingId(null);
      setReplyText("");
      await loadConsultations();
      setMsg(
        tText(
          lang,
          "پاسخ مشاور ثبت شد و اعلان ایمیلی و درون‌برنامه‌ای برای کاربر ارسال گردید.",
          "Advisor response saved and email/in-app notification sent to the requester."
        )
      );
    } catch (err) {
      setMsg(err instanceof ApiError ? err.localized(lang) : "Failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <MihrabBanner
        badge={
          isAdvisorOrAdmin
            ? tText(lang, "میز کار مشاوران تخصصی ZAGROUS", "ZAGROUS Advisor Workbench")
            : tText(lang, "ZAGROUS BARAZESH • مشاوره تخصصی تجارت جهانی", "ZAGROUS BARAZESH • Global Trade Advisory")
        }
        title={tText(
          lang,
          "سامانه مشاوره تخصصی خرید، فروش و حمل فرآورده‌های انرژی",
          "Oil, Gas & Petrochemical Trade Consultation Desk"
        )}
        subtitle={tText(
          lang,
          "مشاوره حقوقی و فنی در تنظیم شرایط Incoterms، اعتبارات اسنادی، کدهای تعرفه و پوشش ریسک‌های حمل دریایی",
          "Expert guidance on Incoterms structuring, Documentary Credits (LC), HS tariff classification, and demurrage risk"
        )}
      />

      {msg && (
        <div
          className="p-3.5 rounded-xl text-sm font-semibold"
          style={{ backgroundColor: "var(--color-emerald-bg)", color: "var(--color-emerald)" }}
        >
          {msg}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Submit New Consultation Request */}
        <div className="lg:col-span-5 arena-card p-6 space-y-4">
          <h2 className="text-base font-bold m-0 flex items-center gap-2">
            <MessageSquarePlus className="w-5 h-5 text-[#0E8C9B]" />
            <span>{tText(lang, "ثبت درخواست مشاوره جدید", "Request Trade Consultation")}</span>
          </h2>

          <form onSubmit={handleCreate} className="space-y-3.5">
            <div>
              <label className="block text-xs font-bold mb-1">
                {tText(lang, "حوزه تخصصی کالا", "Industry Sector")}
              </label>
              <select
                value={sector}
                onChange={(e) => setSector(e.target.value)}
                className="w-full px-3 py-2 rounded-lg text-sm border"
                style={{
                  borderColor: "var(--color-border)",
                  backgroundColor: "var(--color-bg-surface)",
                  color: "var(--color-ink)",
                }}
              >
                {Object.entries(SECTOR_LABELS).map(([k, v]) => (
                  <option key={k} value={k}>
                    {lang === "fa" ? v.fa : v.en}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold mb-1">
                {tText(lang, "موضوع مشاوره *", "Consultation Topic *")}
              </label>
              <input
                type="text"
                required
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                placeholder={tText(
                  lang,
                  "مثال: بررسی تلرانس وزنی در قرارداد صادرات متانول",
                  "e.g. Weight tolerance clause in CFR Methanol export contract"
                )}
                className="w-full px-3.5 py-2 rounded-lg text-sm border bg-transparent"
                style={{ borderColor: "var(--color-border)" }}
              />
            </div>

            <div>
              <label className="block text-xs font-bold mb-1">
                {tText(lang, "شرح موضوع و سؤالات کلیدی", "Details & Specific Questions")}
              </label>
              <textarea
                rows={4}
                value={details}
                onChange={(e) => setDetails(e.target.value)}
                placeholder={tText(
                  lang,
                  "جزئیات معامله، بندر مبدأ/مقصد یا ابهام اسنادی خود را شرح دهید...",
                  "Describe your shipment terms, ports, or documentary questions..."
                )}
                className="w-full px-3.5 py-2 rounded-lg text-sm border bg-transparent"
                style={{ borderColor: "var(--color-border)" }}
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2.5 px-4 text-sm font-semibold btn-turquoise flex items-center justify-center gap-2"
            >
              <Send className="w-4 h-4" />
              <span>{tText(lang, "ارسال درخواست به مشاور ZAGROUS", "Submit to ZAGROUS Advisor")}</span>
            </button>
          </form>
        </div>

        {/* Consultation Queue / History */}
        <div className="lg:col-span-7 arena-card p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-bold m-0">
              {isAdvisorOrAdmin
                ? tText(lang, "کارتابل درخواست‌های مشاوره کاربران", "Incoming Consultation Queue")
                : tText(lang, "پیگیری درخواست‌های مشاوره من", "My Consultation History")}{" "}
              ({localizeDigits(items.length, lang)})
            </h2>

            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="px-3 py-1.5 rounded-lg text-xs border"
              style={{
                borderColor: "var(--color-border)",
                backgroundColor: "var(--color-bg-surface)",
                color: "var(--color-ink)",
              }}
            >
              <option value="">{tText(lang, "همه وضعیت‌ها", "All Statuses")}</option>
              <option value="new">{tText(lang, "جدید", "New")}</option>
              <option value="in_review">{tText(lang, "در حال بررسی", "In Review")}</option>
              <option value="answered">{tText(lang, "پاسخ‌داده‌شده", "Answered")}</option>
            </select>
          </div>

          {items.length === 0 ? (
            <div className="p-10 text-center text-sm" style={{ color: "var(--color-ink-muted)" }}>
              {tText(lang, "موردی برای نمایش وجود ندارد.", "No consultation requests found.")}
            </div>
          ) : (
            <div className="space-y-4">
              {items.map((c) => {
                const st = CONSULTATION_STATUS_LABELS[c.status] || CONSULTATION_STATUS_LABELS.new;
                const sec = SECTOR_LABELS[c.sector] || { fa: c.sector, en: c.sector };
                return (
                  <div
                    key={c.id}
                    className="p-4 rounded-xl border space-y-2.5"
                    style={{
                      borderColor: "var(--color-border)",
                      backgroundColor: "var(--color-bg-elevated)",
                    }}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-bold text-sm">{c.topic}</span>
                      <span
                        className="px-2.5 py-0.5 rounded-full text-xs font-bold"
                        style={{
                          backgroundColor:
                            c.status === "answered"
                              ? "var(--color-emerald-bg)"
                              : c.status === "in_review"
                              ? "var(--color-amber-bg)"
                              : "var(--color-terracotta-bg)",
                          color:
                            c.status === "answered"
                              ? "var(--color-emerald)"
                              : c.status === "in_review"
                              ? "var(--color-gold)"
                              : "var(--color-terracotta)",
                        }}
                      >
                        {tText(lang, st.fa, st.en)}
                      </span>
                    </div>

                    <div className="text-xs" style={{ color: "var(--color-ink-muted)" }}>
                      <strong>{c.requester_name}</strong>
                      {c.organization_name ? ` (${c.organization_name})` : ""} •{" "}
                      {tText(lang, sec.fa, sec.en)} • {formatDate(c.created_at, lang)}
                    </div>

                    {c.details && <p className="m-0 text-xs leading-relaxed">{c.details}</p>}

                    {c.advisor_response && (
                      <div
                        className="p-3 rounded-lg border-s-4"
                        style={{
                          backgroundColor: "var(--color-bg-surface)",
                          borderInlineStartColor: "var(--color-turquoise)",
                        }}
                      >
                        <div className="text-xs font-bold text-[#0E8C9B] flex items-center gap-1 mb-1">
                          <UserCheck className="w-3.5 h-3.5" />
                          <span>
                            {tText(
                              lang,
                              `پاسخ مشاور (${c.advisor_name || "ZAGROUS"}):`,
                              `Advisor Response (${c.advisor_name || "ZAGROUS"}):`
                            )}
                          </span>
                        </div>
                        <p className="m-0 text-xs leading-relaxed">{c.advisor_response}</p>
                      </div>
                    )}

                    {isAdvisorOrAdmin && (
                      <div className="pt-1">
                        {replyingId === c.id ? (
                          <div className="space-y-2 pt-2 border-t" style={{ borderColor: "var(--color-border)" }}>
                            <textarea
                              rows={3}
                              value={replyText}
                              onChange={(e) => setReplyText(e.target.value)}
                              placeholder={tText(
                                lang,
                                "پاسخ کارشناسی خود را بنویسید...",
                                "Write expert advisory response..."
                              )}
                              className="w-full px-3 py-2 rounded-lg text-xs border bg-[var(--color-bg-surface)]"
                              style={{ borderColor: "var(--color-border)" }}
                            />
                            <div className="flex items-center justify-between gap-2">
                              <select
                                value={replyStatus}
                                onChange={(e) => setReplyStatus(e.target.value as any)}
                                className="px-2.5 py-1.5 rounded text-xs border"
                                style={{
                                  borderColor: "var(--color-border)",
                                  backgroundColor: "var(--color-bg-surface)",
                                  color: "var(--color-ink)",
                                }}
                              >
                                <option value="in_review">{tText(lang, "در حال بررسی", "In Review")}</option>
                                <option value="answered">{tText(lang, "پاسخ‌داده‌شده (نهایی)", "Answered")}</option>
                              </select>
                              <div className="flex gap-2">
                                <button
                                  type="button"
                                  onClick={() => setReplyingId(null)}
                                  className="px-3 py-1.5 rounded text-xs border bg-transparent cursor-pointer"
                                  style={{ borderColor: "var(--color-border)" }}
                                >
                                  {tText(lang, "انصراف", "Cancel")}
                                </button>
                                <button
                                  type="button"
                                  onClick={() => handleAdvisorRespond(c.id)}
                                  className="btn-turquoise px-3.5 py-1.5 text-xs font-semibold"
                                >
                                  {tText(lang, "ثبت و ارسال پاسخ", "Send Response")}
                                </button>
                              </div>
                            </div>
                          </div>
                        ) : (
                          <button
                            type="button"
                            onClick={() => {
                              setReplyingId(c.id);
                              setReplyText(c.advisor_response || "");
                              setReplyStatus("answered");
                            }}
                            className="text-xs font-semibold text-[#0E8C9B] underline bg-transparent border-0 cursor-pointer p-0"
                          >
                            {c.advisor_response
                              ? tText(lang, "ویرایش پاسخ مشاور", "Edit Advisor Response")
                              : tText(lang, "ثبت پاسخ کارشناسی", "Write Advisor Response")}
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
