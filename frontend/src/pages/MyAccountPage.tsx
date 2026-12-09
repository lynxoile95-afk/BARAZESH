import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Building2,
  CheckCircle2,
  Clock,
  KeyRound,
  Mail,
  MessageSquareQuote,
  Phone,
  Shield,
  UserCheck,
  XCircle,
} from "lucide-react";
import { GoldRosetteDivider, MihrabBanner } from "../components/motifs/IsfahanMotifs";
import { useThemeLanguage } from "../context/ThemeLanguageContext";
import { useAuth } from "../context/AuthContext";
import { ApiError, apiFetch } from "../api/client";
import { formatDate, localizeDigits } from "../i18n/formatters";
import {
  CONSULTATION_STATUS_LABELS,
  ROLE_LABELS,
  SECTOR_LABELS,
  SUBSCRIPTION_LABELS,
  tText,
} from "../i18n/translations";

interface ConsultationItem {
  id: number;
  sector: string;
  topic: string;
  details: string | null;
  status: "new" | "in_review" | "answered";
  advisor_name: string | null;
  advisor_response: string | null;
  responded_at: string | null;
  created_at: string;
}

export const MyAccountPage: React.FC = () => {
  const { lang } = useThemeLanguage();
  const { user, notifications, refreshMe } = useAuth();
  const [consultations, setConsultations] = useState<ConsultationItem[]>([]);
  const [totpSetup, setTotpSetup] = useState<{ secret: string; provisioning_uri: string } | null>(null);
  const [totpCode, setTotpCode] = useState("");
  const [totpMsg, setTotpMsg] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<ConsultationItem[]>("/api/consultations")
      .then(setConsultations)
      .catch(() => setConsultations([]));
  }, []);

  if (!user) return null;

  const subInfo = SUBSCRIPTION_LABELS[user.subscription_status] || SUBSCRIPTION_LABELS.pending;
  const sectorInfo = SECTOR_LABELS[user.activity_sector] || {
    fa: user.activity_sector,
    en: user.activity_sector,
  };
  const roleInfo = ROLE_LABELS[user.role] || { fa: user.role, en: user.role };

  const handleInitTotp = async () => {
    setTotpMsg(null);
    const data = await apiFetch<{ secret: string; provisioning_uri: string }>("/api/auth/totp/setup", {
      method: "POST",
    });
    setTotpSetup(data);
  };

  const handleEnableTotp = async (e: React.FormEvent) => {
    e.preventDefault();
    setTotpMsg(null);
    try {
      await apiFetch("/api/auth/totp/enable", {
        method: "POST",
        body: JSON.stringify({ code: totpCode }),
      });
      setTotpSetup(null);
      setTotpCode("");
      await refreshMe();
      setTotpMsg(tText(lang, "احراز هویت دومرحله‌ای با موفقیت فعال شد.", "2FA TOTP enabled successfully."));
    } catch (err) {
      setTotpMsg(err instanceof ApiError ? err.localized(lang) : "Invalid code");
    }
  };

  const handleDisableTotp = async () => {
    await apiFetch("/api/auth/totp/disable", { method: "POST" });
    await refreshMe();
    setTotpMsg(tText(lang, "احراز هویت دومرحله‌ای غیرفعال شد.", "2FA TOTP disabled."));
  };

  return (
    <div className="space-y-6">
      <MihrabBanner
        badge={tText(lang, roleInfo.fa, roleInfo.en)}
        title={tText(lang, `حساب کاربری — ${user.full_name}`, `My Account — ${user.full_name}`)}
        subtitle={tText(
          lang,
          "مدیریت مشخصات هویتی رمزنگاری‌شده، وضعیت اشتراک سازمانی، امنیت دومرحله‌ای و پیگیری درخواست‌های مشاوره",
          "Manage encrypted identity credentials, subscription status, optional 2FA security, and consultation requests"
        )}
      />

      {/* Subscription Status Banner */}
      <div
        className="arena-card p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-s-4"
        style={{
          borderInlineStartColor:
            user.subscription_status === "approved"
              ? "var(--color-emerald)"
              : user.subscription_status === "rejected"
              ? "var(--color-terracotta)"
              : "var(--color-gold)",
        }}
      >
        <div className="flex items-start gap-3.5">
          {user.subscription_status === "approved" ? (
            <CheckCircle2 className="w-7 h-7 shrink-0 text-[#1F7A5C] mt-0.5" />
          ) : user.subscription_status === "rejected" ? (
            <XCircle className="w-7 h-7 shrink-0 text-[#A8452A] mt-0.5" />
          ) : (
            <Clock className="w-7 h-7 shrink-0 text-[#C9A227] mt-0.5" />
          )}
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-sm font-semibold" style={{ color: "var(--color-ink-muted)" }}>
                {tText(lang, "وضعیت اشتراک Smart Trade Folder:", "Smart Trade Folder Subscription:")}
              </span>
              <span
                className="px-3 py-0.5 rounded-full text-xs font-bold"
                style={{
                  backgroundColor:
                    user.subscription_status === "approved"
                      ? "var(--color-emerald-bg)"
                      : user.subscription_status === "rejected"
                      ? "var(--color-terracotta-bg)"
                      : "var(--color-amber-bg)",
                  color:
                    user.subscription_status === "approved"
                      ? "var(--color-emerald)"
                      : user.subscription_status === "rejected"
                      ? "var(--color-terracotta)"
                      : "var(--color-gold)",
                }}
              >
                {tText(lang, subInfo.fa, subInfo.en)}
              </span>
            </div>
            <p className="m-0 mt-1.5 text-sm" style={{ color: "var(--color-ink-muted)" }}>
              {user.subscription_status === "approved"
                ? tText(
                    lang,
                    "اشتراک شما فعال است و امکان ساخت پرونده بازرگانی، استخراج اسناد و دریافت گزارش PDF فراهم می‌باشد.",
                    "Your subscription is active. You have full access to create trade cases, verify documents, and export PDF reports."
                  )
                : tText(
                    lang,
                    "درخواست اشتراک شما ثبت شده و برای مدیر ZAGROUS ارسال گردیده است. پس از تأیید مدیر، بخش پرونده‌های بازرگانی باز خواهد شد.",
                    "Your subscription request has been sent to the ZAGROUS Admin. Trade case creation unlocks immediately upon approval."
                  )}
            </p>
            {user.subscription_note && (
              <p className="m-0 mt-1 text-xs font-semibold">
                {tText(lang, "یادداشت مدیر: ", "Admin Note: ")}
                {user.subscription_note}
              </p>
            )}
          </div>
        </div>

        {user.subscription_status === "approved" && (
          <Link
            to="/cases"
            className="btn-turquoise px-4 py-2.5 text-sm font-semibold no-underline text-center shrink-0"
          >
            {tText(lang, "ورود به پرونده‌های بازرگانی", "Open Trade Cases")}
          </Link>
        )}
      </div>

      {/* Profile Details & 2FA TOTP Security */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 arena-card p-6">
          <h2 className="text-lg font-bold m-0 mb-4 flex items-center gap-2">
            <UserCheck className="w-5 h-5 text-[#0E8C9B]" />
            <span>{tText(lang, "مشخصات ثبت‌شده کاربر و سازمان", "Registered Identity & Organization")}</span>
          </h2>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
            <div className="p-3.5 rounded-lg" style={{ backgroundColor: "var(--color-bg-elevated)" }}>
              <div className="text-xs" style={{ color: "var(--color-ink-muted)" }}>
                {tText(lang, "نوع شخصیت", "Entity Type")}
              </div>
              <div className="font-semibold mt-0.5">
                {user.person_type === "legal"
                  ? tText(lang, "شخص حقوقی", "Legal Entity")
                  : tText(lang, "شخص حقیقی", "Natural Person")}
              </div>
            </div>

            {user.organization_name && (
              <div className="p-3.5 rounded-lg" style={{ backgroundColor: "var(--color-bg-elevated)" }}>
                <div className="text-xs flex items-center gap-1" style={{ color: "var(--color-ink-muted)" }}>
                  <Building2 className="w-3.5 h-3.5" />
                  <span>{tText(lang, "شرکت / سازمان", "Organization")}</span>
                </div>
                <div className="font-semibold mt-0.5">{user.organization_name}</div>
              </div>
            )}

            <div className="p-3.5 rounded-lg" style={{ backgroundColor: "var(--color-bg-elevated)" }}>
              <div className="text-xs flex items-center gap-1" style={{ color: "var(--color-ink-muted)" }}>
                <Mail className="w-3.5 h-3.5" />
                <span>{tText(lang, "ایمیل سازمانی", "Email")}</span>
              </div>
              <div className="font-semibold mt-0.5" dir="ltr">
                {user.email}
              </div>
            </div>

            <div className="p-3.5 rounded-lg" style={{ backgroundColor: "var(--color-bg-elevated)" }}>
              <div className="text-xs flex items-center gap-1" style={{ color: "var(--color-ink-muted)" }}>
                <Phone className="w-3.5 h-3.5" />
                <span>{tText(lang, "تلفن (پنهان‌سازی‌شده)", "Phone (Masked)")}</span>
              </div>
              <div className="font-semibold mt-0.5 font-mono" dir="ltr">
                {user.phone_masked}
              </div>
            </div>

            <div className="p-3.5 rounded-lg" style={{ backgroundColor: "var(--color-bg-elevated)" }}>
              <div className="text-xs flex items-center gap-1" style={{ color: "var(--color-ink-muted)" }}>
                <Shield className="w-3.5 h-3.5" />
                <span>{tText(lang, "شناسه ملی / پاسپورت (رمزنگاری‌شده)", "National ID / Passport (Encrypted)")}</span>
              </div>
              <div className="font-semibold mt-0.5 font-mono" dir="ltr">
                {user.national_id_masked}
              </div>
            </div>

            <div className="p-3.5 rounded-lg" style={{ backgroundColor: "var(--color-bg-elevated)" }}>
              <div className="text-xs" style={{ color: "var(--color-ink-muted)" }}>
                {tText(lang, "حوزه فعالیت و تاریخ عضویت", "Activity Sector & Joined Date")}
              </div>
              <div className="font-semibold mt-0.5">
                {tText(lang, sectorInfo.fa, sectorInfo.en)} • {formatDate(user.created_at, lang)}
              </div>
            </div>
          </div>
        </div>

        {/* 2FA TOTP Card */}
        <div className="arena-card p-6 flex flex-col justify-between">
          <div>
            <h2 className="text-lg font-bold m-0 mb-2 flex items-center gap-2">
              <KeyRound className="w-5 h-5 text-[#C9A227]" />
              <span>{tText(lang, "احراز هویت دومرحله‌ای (TOTP)", "Two-Factor Security (TOTP)")}</span>
            </h2>
            <p className="text-xs leading-relaxed" style={{ color: "var(--color-ink-muted)" }}>
              {tText(
                lang,
                "ویژه مدیران و کارشناسان بازرگانی جهت حفاظت مضاعف از اسناد تجاری حساس با نرم‌افزارهای Authenticator.",
                "Optional RFC-6238 TOTP protection recommended for ZAGROUS Admins and Trade Specialists."
              )}
            </p>

            {totpMsg && (
              <div className="my-3 p-2.5 rounded-lg text-xs font-semibold" style={{ backgroundColor: "var(--color-bg-elevated)" }}>
                {totpMsg}
              </div>
            )}

            {user.totp_enabled ? (
              <div className="mt-4 space-y-3">
                <div
                  className="p-3 rounded-lg text-xs font-semibold"
                  style={{ backgroundColor: "var(--color-emerald-bg)", color: "var(--color-emerald)" }}
                >
                  {tText(lang, "✓ احراز دومرحله‌ای روی حساب شما فعال است.", "✓ 2FA TOTP is currently enabled.")}
                </div>
                <button
                  type="button"
                  onClick={handleDisableTotp}
                  className="w-full py-2 px-3 rounded-lg text-xs font-semibold border cursor-pointer bg-transparent"
                  style={{ borderColor: "var(--color-terracotta)", color: "var(--color-terracotta)" }}
                >
                  {tText(lang, "غیرفعال‌سازی TOTP", "Disable TOTP")}
                </button>
              </div>
            ) : !totpSetup ? (
              <button
                type="button"
                onClick={handleInitTotp}
                className="mt-4 w-full py-2.5 px-4 text-xs font-semibold btn-turquoise"
              >
                {tText(lang, "راه‌اندازی رمز سازگار با Google Authenticator", "Configure Authenticator TOTP")}
              </button>
            ) : (
              <form onSubmit={handleEnableTotp} className="mt-3 space-y-2.5 animate-panel-in">
                <div className="p-2.5 rounded bg-[var(--color-bg-elevated)] text-xs font-mono break-all" dir="ltr">
                  Secret: {totpSetup.secret}
                </div>
                <input
                  type="text"
                  maxLength={6}
                  required
                  value={totpCode}
                  onChange={(e) => setTotpCode(e.target.value)}
                  placeholder="6-digit code"
                  dir="ltr"
                  className="w-full px-3 py-2 rounded-lg text-xs border bg-transparent text-center font-bold tracking-widest"
                  style={{ borderColor: "var(--color-border)" }}
                />
                <button type="submit" className="w-full py-2 px-3 text-xs font-semibold btn-turquoise">
                  {tText(lang, "تأیید و فعال‌سازی", "Verify & Enable")}
                </button>
              </form>
            )}
          </div>
        </div>
      </div>

      <GoldRosetteDivider />

      {/* User's Consultation Requests */}
      <div className="arena-card p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <h2 className="text-lg font-bold m-0 flex items-center gap-2">
            <MessageSquareQuote className="w-5 h-5 text-[#0E8C9B]" />
            <span>
              {tText(lang, "درخواست‌های مشاوره بازرگانی من", "My Commodity Consultation Requests")} (
              {localizeDigits(consultations.length, lang)})
            </span>
          </h2>
          <Link
            to="/consultations"
            className="btn-turquoise px-3.5 py-2 text-xs font-semibold no-underline"
          >
            {tText(lang, "+ ثبت درخواست مشاوره جدید", "+ New Consultation Request")}
          </Link>
        </div>

        {consultations.length === 0 ? (
          <div
            className="p-8 rounded-xl text-center border border-dashed"
            style={{ borderColor: "var(--color-border)", color: "var(--color-ink-muted)" }}
          >
            <p className="m-0 text-sm">
              {tText(
                lang,
                "هنوز درخواست مشاوره‌ای ثبت نکرده‌اید. برای دریافت نظر مشاوران تخصصی ZAGROUS از دکمه بالا استفاده کنید.",
                "You have not submitted any consultation requests yet."
              )}
            </p>
          </div>
        ) : (
          <div className="space-y-3.5">
            {consultations.map((c) => {
              const st = CONSULTATION_STATUS_LABELS[c.status] || CONSULTATION_STATUS_LABELS.new;
              const sec = SECTOR_LABELS[c.sector] || { fa: c.sector, en: c.sector };
              return (
                <div
                  key={c.id}
                  className="p-4 rounded-xl border"
                  style={{
                    borderColor: "var(--color-border)",
                    backgroundColor: "var(--color-bg-elevated)",
                  }}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                    <span className="font-bold text-sm">{c.topic}</span>
                    <span
                      className="px-2.5 py-0.5 rounded-full text-xs font-semibold"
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
                  <div className="text-xs mb-2" style={{ color: "var(--color-ink-muted)" }}>
                    {tText(lang, sec.fa, sec.en)} • {formatDate(c.created_at, lang)}
                  </div>
                  {c.details && <p className="m-0 text-xs leading-relaxed mb-2">{c.details}</p>}
                  {c.advisor_response && (
                    <div
                      className="mt-2 p-3 rounded-lg border-s-4"
                      style={{
                        backgroundColor: "var(--color-bg-surface)",
                        borderInlineStartColor: "var(--color-turquoise)",
                      }}
                    >
                      <div className="text-xs font-bold text-[#0E8C9B] mb-1">
                        {tText(
                          lang,
                          `پاسخ مشاور (${c.advisor_name || "مشاور ZAGROUS"}):`,
                          `Advisor Response (${c.advisor_name || "ZAGROUS Advisor"}):`
                        )}
                      </div>
                      <p className="m-0 text-xs leading-relaxed">{c.advisor_response}</p>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Email & System Notification Log */}
      {notifications.length > 0 && (
        <div className="arena-card p-6">
          <h2 className="text-base font-bold m-0 mb-3">
            {tText(lang, "سابقه ایمیل‌ها و اعلان‌های ارسالی به حساب شما", "Recent Account & Email Notifications")}
          </h2>
          <div className="divide-y divide-[var(--color-border)] text-xs">
            {notifications.slice(0, 6).map((n) => (
              <div key={n.id} className="py-2.5 flex flex-col sm:flex-row sm:items-center justify-between gap-1">
                <div>
                  <span className="font-semibold">{lang === "fa" ? n.title_fa : n.title_en}</span>
                  <span className="mx-2 opacity-40">—</span>
                  <span style={{ color: "var(--color-ink-muted)" }}>
                    {lang === "fa" ? n.body_fa : n.body_en}
                  </span>
                </div>
                <span className="shrink-0 opacity-70">{formatDate(n.created_at, lang, true)}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
