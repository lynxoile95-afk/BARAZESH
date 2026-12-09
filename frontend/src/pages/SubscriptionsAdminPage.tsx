import React, { useCallback, useEffect, useState } from "react";
import { Check, History, ShieldCheck, X } from "lucide-react";
import { MihrabBanner } from "../components/motifs/IsfahanMotifs";
import { useThemeLanguage } from "../context/ThemeLanguageContext";
import { apiFetch } from "../api/client";
import { formatDate, localizeDigits } from "../i18n/formatters";
import { SECTOR_LABELS, SUBSCRIPTION_LABELS, tText } from "../i18n/translations";

export const SubscriptionsAdminPage: React.FC = () => {
  const { lang } = useThemeLanguage();
  const [subs, setSubs] = useState<any[]>([]);
  const [audits, setAudits] = useState<any[]>([]);
  const [tab, setTab] = useState<"subs" | "audit">("subs");
  const [msg, setMsg] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    const [s, a] = await Promise.all([
      apiFetch<any[]>("/api/admin/subscriptions"),
      apiFetch<any[]>("/api/admin/audit-logs?limit=80"),
    ]);
    setSubs(s);
    setAudits(a);
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleDecision = async (id: number, decision: "approve" | "reject") => {
    await apiFetch(`/api/admin/subscriptions/${id}/${decision}`, {
      method: "POST",
      body: JSON.stringify({
        note:
          decision === "approve"
            ? "تأیید هویت و فعال‌سازی دسترسی سازمانی Smart Trade Folder"
            : "نیاز به تکمیل مستندات ثبتی شرکت",
      }),
    });
    await loadData();
    setMsg(
      decision === "approve"
        ? tText(lang, "اشتراک کاربر تأیید و فعال شد.", "Subscription approved and activated.")
        : tText(lang, "درخواست اشتراک رد شد.", "Subscription declined.")
    );
  };

  return (
    <div className="space-y-6">
      <MihrabBanner
        badge={tText(lang, "پنل مدیریت کلان ZAGROUS", "ZAGROUS Executive Governance")}
        title={tText(lang, "مدیریت درخواست‌های اشتراک و لاگ حسابرسی امنیتی", "Subscription Approvals & System Audit Log")}
        subtitle={tText(
          lang,
          "بررسی و تأیید متقاضیان حقیقی و حقوقی و رصد کامل تغییرات داده‌های استخراج‌شده در تمام پرونده‌ها",
          "Approve natural and corporate subscriber accounts and inspect immutable audit logs across all trade cases"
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

      <div className="flex gap-2">
        <button
          type="button"
          onClick={() => setTab("subs")}
          className={`px-4 py-2.5 rounded-xl text-sm font-bold border cursor-pointer flex items-center gap-2 ${
            tab === "subs" ? "bg-[#0E8C9B] text-white border-[#C9A227]" : "arena-card"
          }`}
        >
          <ShieldCheck className="w-4 h-4" />
          <span>
            {tText(lang, "درخواست‌های اشتراک", "Subscriptions")} ({localizeDigits(subs.length, lang)})
          </span>
        </button>
        <button
          type="button"
          onClick={() => setTab("audit")}
          className={`px-4 py-2.5 rounded-xl text-sm font-bold border cursor-pointer flex items-center gap-2 ${
            tab === "audit" ? "bg-[#0E8C9B] text-white border-[#C9A227]" : "arena-card"
          }`}
        >
          <History className="w-4 h-4" />
          <span>
            {tText(lang, "لاگ حسابرسی (AuditLog)", "Audit Logs")} ({localizeDigits(audits.length, lang)})
          </span>
        </button>
      </div>

      {tab === "subs" ? (
        <div className="arena-card overflow-hidden">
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
                  <th className="py-3 px-4 text-start">{tText(lang, "متقاضی / سازمان", "Subscriber")}</th>
                  <th className="py-3 px-4 text-start">{tText(lang, "ایمیل و تلفن", "Contact")}</th>
                  <th className="py-3 px-4 text-start">{tText(lang, "حوزه فعالیت", "Sector")}</th>
                  <th className="py-3 px-4 text-center">{tText(lang, "وضعیت", "Status")}</th>
                  <th className="py-3 px-4 text-center">{tText(lang, "اقدام مدیر", "Action")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--color-border)]">
                {subs.map((s) => {
                  const st = SUBSCRIPTION_LABELS[s.status] || SUBSCRIPTION_LABELS.pending;
                  const sec = SECTOR_LABELS[s.activity_sector] || {
                    fa: s.activity_sector,
                    en: s.activity_sector,
                  };
                  return (
                    <tr key={s.id}>
                      <td className="py-3.5 px-4">
                        <div className="font-bold">{s.full_name}</div>
                        <div className="text-xs" style={{ color: "var(--color-ink-muted)" }}>
                          {s.person_type === "legal"
                            ? `${tText(lang, "حقوقی:", "Legal:")} ${s.organization_name || "—"}`
                            : tText(lang, "شخص حقیقی", "Natural Person")}{" "}
                          • ID: <span className="font-mono">{s.national_id_masked}</span>
                        </div>
                      </td>
                      <td className="py-3.5 px-4 text-xs font-mono" dir="ltr">
                        <div>{s.email}</div>
                        <div className="opacity-75">{s.phone_masked}</div>
                      </td>
                      <td className="py-3.5 px-4 text-xs">{tText(lang, sec.fa, sec.en)}</td>
                      <td className="py-3.5 px-4 text-center">
                        <span
                          className="px-2.5 py-1 rounded-full text-xs font-bold"
                          style={{
                            backgroundColor:
                              s.status === "approved"
                                ? "var(--color-emerald-bg)"
                                : s.status === "rejected"
                                ? "var(--color-terracotta-bg)"
                                : "var(--color-amber-bg)",
                            color:
                              s.status === "approved"
                                ? "var(--color-emerald)"
                                : s.status === "rejected"
                                ? "var(--color-terracotta)"
                                : "var(--color-gold)",
                          }}
                        >
                          {tText(lang, st.fa, st.en)}
                        </span>
                      </td>
                      <td className="py-3.5 px-4 text-center">
                        <div className="inline-flex items-center gap-1.5">
                          {s.status !== "approved" && (
                            <button
                              type="button"
                              onClick={() => handleDecision(s.id, "approve")}
                              className="px-3 py-1.5 rounded-lg text-xs font-bold text-white bg-[#1F7A5C] border-0 cursor-pointer inline-flex items-center gap-1"
                            >
                              <Check className="w-3.5 h-3.5" />
                              <span>{tText(lang, "تأیید اشتراک", "Approve")}</span>
                            </button>
                          )}
                          {s.status !== "rejected" && s.role !== "admin" && (
                            <button
                              type="button"
                              onClick={() => handleDecision(s.id, "reject")}
                              className="px-2.5 py-1.5 rounded-lg text-xs font-semibold text-[#A8452A] border border-[#A8452A] bg-transparent cursor-pointer inline-flex items-center gap-1"
                            >
                              <X className="w-3.5 h-3.5" />
                              <span>{tText(lang, "رد", "Reject")}</span>
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="arena-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-xs">
              <thead>
                <tr
                  className="text-white"
                  style={{
                    backgroundColor: "var(--color-lapis)",
                    borderBottom: "2px solid var(--color-gold)",
                  }}
                >
                  <th className="py-3 px-4 text-start">{tText(lang, "زمان", "Timestamp")}</th>
                  <th className="py-3 px-4 text-start">{tText(lang, "کاربر اقدام‌کننده", "Actor")}</th>
                  <th className="py-3 px-4 text-start">{tText(lang, "عملیات", "Action")}</th>
                  <th className="py-3 px-4 text-start">{tText(lang, "فیلد / موجودیت", "Entity / Field")}</th>
                  <th className="py-3 px-4 text-start">{tText(lang, "مقدار قبلی → جدید", "Old → New Value")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--color-border)]">
                {audits.map((l) => (
                  <tr key={l.id}>
                    <td className="py-2.5 px-4 whitespace-nowrap">{formatDate(l.created_at, lang, true)}</td>
                    <td className="py-2.5 px-4 font-mono" dir="ltr">
                      {l.actor_email || "system"}
                    </td>
                    <td className="py-2.5 px-4 font-bold text-[#0E8C9B]">{l.action}</td>
                    <td className="py-2.5 px-4 font-mono">
                      {l.entity_type}
                      {l.field_name ? ` (${l.field_name})` : ""}
                    </td>
                    <td className="py-2.5 px-4 font-mono" dir="ltr">
                      {l.old_value ? <span className="text-[#A8452A] line-through me-1">{l.old_value}</span> : null}
                      {l.new_value ? <span className="text-[#1F7A5C] font-semibold">{l.new_value}</span> : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
