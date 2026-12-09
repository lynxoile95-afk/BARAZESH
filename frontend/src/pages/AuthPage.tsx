import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  CheckCircle2,
  Eye,
  EyeOff,
  Globe,
  KeyRound,
  Lock,
  Moon,
  ShieldAlert,
  Sparkles,
  Sun,
  UserCheck,
} from "lucide-react";
import {
  ArenaLogo,
  EslimiCorner,
  GirihTileFrame,
  GoldRosetteDivider,
  ZagrousBrandShowcase,
} from "../components/motifs/IsfahanMotifs";
import { useThemeLanguage } from "../context/ThemeLanguageContext";
import { AuthUser, useAuth } from "../context/AuthContext";
import { ApiError, apiFetch } from "../api/client";
import { SECTOR_LABELS, tText } from "../i18n/translations";

type AuthTab = "login" | "register" | "forgot";

const DEMO_ACCOUNTS = [
  {
    labelFa: "کارشناس بازرگانی (پرونده‌های نمونه)",
    labelEn: "Trade Specialist (Sample Cases)",
    email: "specialist@arena-petro.ir",
  },
  {
    labelFa: "مدیر ZAGROUS (تأیید اشتراک و قوانین)",
    labelEn: "ZAGROUS Admin (Rules & Approvals)",
    email: "admin@arena-petro.ir",
  },
  {
    labelFa: "مشاور ZAGROUS (پاسخ به مشاوره‌ها)",
    labelEn: "ZAGROUS Advisor (Consultations)",
    email: "advisor@arena-petro.ir",
  },
  {
    labelFa: "کاربر حقوقی فعال (نفت سپاهان)",
    labelEn: "Approved Corporate Trader",
    email: "trader@sepahan-oil.ir",
  },
  {
    labelFa: "کاربر در انتظار تأیید اشتراک",
    labelEn: "Pending Subscription User",
    email: "pending@zagros-gas.ir",
  },
];

export const AuthPage: React.FC = () => {
  const { lang, toggleLang, resolvedTheme, setThemeMode } = useThemeLanguage();
  const { setSession } = useAuth();
  const navigate = useNavigate();

  const [tab, setTab] = useState<AuthTab>("login");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // Login State
  const [identifier, setIdentifier] = useState("specialist@arena-petro.ir");
  const [loginPassword, setLoginPassword] = useState("Arena@2026!");
  const [showPass, setShowPass] = useState(false);
  const [requiresTotp, setRequiresTotp] = useState(false);
  const [totpCode, setTotpCode] = useState("");

  // Registration State
  const [personType, setPersonType] = useState<"natural" | "legal">("natural");
  const [orgName, setOrgName] = useState("");
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [nationalId, setNationalId] = useState("");
  const [countryCode, setCountryCode] = useState("+98");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [regPassword, setRegPassword] = useState("");
  const [sector, setSector] = useState("petrochemical");
  const [wantsConsultation, setWantsConsultation] = useState(false);
  const [consultationTopic, setConsultationTopic] = useState("");
  const [consultationDetails, setConsultationDetails] = useState("");
  const [acceptedTerms, setAcceptedTerms] = useState(false);

  // Forgot & Reset Password State
  const [forgotEmail, setForgotEmail] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [resetStage, setResetStage] = useState(false);

  const switchTab = (next: AuthTab) => {
    setTab(next);
    setErrorMsg(null);
    setSuccessMsg(null);
    setRequiresTotp(false);
  };

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setSuccessMsg(null);
    if (!identifier.trim() || !loginPassword) {
      setErrorMsg(
        tText(
          lang,
          "لطفاً ایمیل/تلفن و گذرواژه را وارد کنید.",
          "Please enter your email/phone and password."
        )
      );
      return;
    }

    setSubmitting(true);
    try {
      const res = await apiFetch<{
        requires_totp?: boolean;
        access_token?: string;
        refresh_token?: string;
        user?: AuthUser;
        message_fa?: string;
        message_en?: string;
      }>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({
          identifier: identifier.trim(),
          password: loginPassword,
          totp_code: requiresTotp ? totpCode.trim() : undefined,
        }),
      });

      if (res.requires_totp) {
        setRequiresTotp(true);
        setSuccessMsg(
          lang === "fa"
            ? res.message_fa || "کد تأیید دومرحله‌ای را وارد کنید."
            : res.message_en || "Enter your 6-digit TOTP code."
        );
        return;
      }

      if (res.access_token && res.user) {
        setSession(res.access_token, res.user, res.refresh_token);
        if (res.user.subscription_status !== "approved" && res.user.role === "user") {
          navigate("/account");
        } else if (res.user.role === "advisor") {
          navigate("/consultations");
        } else {
          navigate("/cases");
        }
      }
    } catch (err) {
      setErrorMsg(
        err instanceof ApiError
          ? err.localized(lang)
          : tText(lang, "خطا در ورود به سامانه.", "Sign-in failed.")
      );
    } finally {
      setSubmitting(false);
    }
  };

  const validateRegisterClientSide = (): string | null => {
    if (personType === "legal" && !orgName.trim()) {
      return tText(
        lang,
        "برای شخص حقوقی، وارد کردن نام شرکت/سازمان الزامی است.",
        "Company / Organization name is required for legal entities."
      );
    }
    if (firstName.trim().length < 2 || lastName.trim().length < 2) {
      return tText(
        lang,
        "نام و نام خانوادگی هر کدام باید حداقل ۲ نویسه باشند.",
        "First name and last name must each be at least 2 characters."
      );
    }
    if (!/^[A-Za-z0-9۰-۹٠-٩]{6,32}$/.test(nationalId.trim())) {
      return tText(
        lang,
        "شماره پاسپورت / کد ملی باید حداقل ۶ نویسه و فقط شامل حروف و عدد باشد.",
        "Passport / National ID must be at least 6 alphanumeric characters."
      );
    }
    const digits = phone.replace(/[^0-9۰-۹]/g, "");
    if (digits.length < 7 || digits.length > 15) {
      return tText(
        lang,
        "شماره تلفن باید بین ۷ تا ۱۵ رقم باشد.",
        "Phone number must contain between 7 and 15 digits."
      );
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      return tText(lang, "فرمت ایمیل معتبر نیست.", "Email format is invalid.");
    }
    if (regPassword.length < 8) {
      return tText(
        lang,
        "گذرواژه باید حداقل ۸ نویسه باشد.",
        "Password must be at least 8 characters."
      );
    }
    if (wantsConsultation && consultationTopic.trim().length < 3) {
      return tText(
        lang,
        "با انتخاب گزینه مشاوره، وارد کردن موضوع مشاوره الزامی است.",
        "Consultation topic is required when requesting consultation."
      );
    }
    if (!acceptedTerms) {
      return tText(
        lang,
        "پذیرش شرایط استفاده و سیاست حریم خصوصی الزامی است.",
        "You must accept the Terms of Use and Privacy Policy."
      );
    }
    return null;
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setSuccessMsg(null);

    const clientErr = validateRegisterClientSide();
    if (clientErr) {
      setErrorMsg(clientErr);
      return;
    }

    setSubmitting(true);
    try {
      const res = await apiFetch<{
        access_token: string;
        refresh_token?: string;
        user: AuthUser;
      }>("/api/auth/register", {
        method: "POST",
        body: JSON.stringify({
          person_type: personType,
          organization_name: personType === "legal" ? orgName.trim() : null,
          first_name: firstName.trim(),
          last_name: lastName.trim(),
          national_or_passport_id: nationalId.trim(),
          country_code: countryCode,
          phone: phone.trim(),
          email: email.trim(),
          password: regPassword,
          activity_sector: sector,
          wants_consultation: wantsConsultation,
          consultation_topic: wantsConsultation ? consultationTopic.trim() : null,
          consultation_details: wantsConsultation ? consultationDetails.trim() : null,
          accepted_terms: acceptedTerms,
        }),
      });
      setSession(res.access_token, res.user, res.refresh_token);
      navigate("/account");
    } catch (err) {
      setErrorMsg(
        err instanceof ApiError
          ? err.localized(lang)
          : tText(lang, "ثبت‌نام انجام نشد.", "Registration failed.")
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleForgotSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setSuccessMsg(null);
    setSubmitting(true);
    try {
      const res = await apiFetch<{
        message_fa: string;
        message_en: string;
        demo_reset_token?: string;
      }>("/api/auth/forgot", {
        method: "POST",
        body: JSON.stringify({ email: forgotEmail.trim() }),
      });
      setSuccessMsg(lang === "fa" ? res.message_fa : res.message_en);
      setResetStage(true);
      if (res.demo_reset_token) {
        setResetToken(res.demo_reset_token);
      }
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.localized(lang) : "Error");
    } finally {
      setSubmitting(false);
    }
  };

  const handleResetSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setSuccessMsg(null);
    setSubmitting(true);
    try {
      const res = await apiFetch<{ message_fa: string; message_en: string }>("/api/auth/reset", {
        method: "POST",
        body: JSON.stringify({ token: resetToken.trim(), new_password: newPassword }),
      });
      setSuccessMsg(lang === "fa" ? res.message_fa : res.message_en);
      setResetStage(false);
      setTab("login");
      setIdentifier(forgotEmail.trim());
      setLoginPassword(newPassword);
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.localized(lang) : "Reset failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen relative flex flex-col justify-between px-4 py-6 sm:px-6">
      <EslimiCorner className="fixed top-3 right-3" />
      <EslimiCorner flipX className="fixed top-3 left-3" />

      {/* Top Quick Controls (Language & Dark Mode) */}
      <div className="max-w-5xl w-full mx-auto flex items-center justify-between z-10 mb-4">
        <div className="flex items-center gap-2.5">
          <ArenaLogo size={38} />
          <div>
            <span className="font-bold text-base tracking-wider">ZAGROUS</span>
            <span className="mx-2 opacity-40">|</span>
            <span className="text-xs" style={{ color: "var(--color-ink-muted)" }}>
              {tText(lang, "زاگرس برازش • راهکارهای هوشمند تجارت جهانی", "BARAZESH • AI-Powered Global Trade Solutions")}
            </span>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={toggleLang}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold arena-card cursor-pointer"
          >
            <Globe className="w-3.5 h-3.5 text-[#0E8C9B]" />
            <span>{lang === "fa" ? "English (LTR)" : "فارسی (RTL)"}</span>
          </button>
          <button
            type="button"
            onClick={() => setThemeMode(resolvedTheme === "dark" ? "light" : "dark")}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold arena-card cursor-pointer"
          >
            {resolvedTheme === "dark" ? (
              <>
                <Sun className="w-3.5 h-3.5 text-[#C9A227]" />
                <span>{tText(lang, "حالت روشن", "Light")}</span>
              </>
            ) : (
              <>
                <Moon className="w-3.5 h-3.5 text-[#1B3A8C]" />
                <span>{tText(lang, "حالت تیره", "Dark")}</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* Main Architectural Mihrab & Girih Tile Sanctuary */}
      <div className="max-w-2xl w-full mx-auto my-auto z-10 animate-mihrab-open">
        <GirihTileFrame>
          {/* Pointed Mihrab Arch Crown */}
          <div
            className="relative pt-9 pb-7 px-6 text-center text-white overflow-hidden"
            style={{ backgroundColor: "var(--color-lapis)" }}
          >
            <svg
              viewBox="0 0 600 140"
              preserveAspectRatio="none"
              aria-hidden="true"
              className="absolute inset-0 w-full h-full pointer-events-none"
            >
              {/* Classic Persian Four-Centered Pointed Mihrab Arch */}
              <path
                d="M15 140 V78 Q120 14 300 6 Q480 14 585 78 V140 Z"
                fill="#0E8C9B"
                fillOpacity="0.28"
                stroke="#C9A227"
                strokeWidth="2"
              />
              <path
                d="M34 140 V86 Q135 26 300 16 Q465 26 566 86 V140"
                fill="none"
                stroke="#3CC4CF"
                strokeWidth="1"
                strokeDasharray="4 4"
              />
            </svg>

            <div className="relative z-10 flex flex-col items-center">
              <ZagrousBrandShowcase className="max-w-md w-full mb-3" />
              <h1 className="mt-1 mb-1 text-2xl sm:text-3xl font-display-persian text-[#F6EFDF]">
                {tText(
                  lang,
                  "درگاه پرونده هوشمند بازرگانی ZAGROUS",
                  "ZAGROUS Smart Trade Folder Sanctuary"
                )}
              </h1>
              <p className="m-0 text-xs sm:text-sm text-[#DCE7F5] max-w-lg">
                {tText(
                  lang,
                  "راهکارهای هوشمند تجارت جهانی زاگرس برازش • تطبیق اسناد، ریشه‌یابی مغایرت‌ها و پایش ریسک بازرگانی",
                  "ZAGROUS BARAZESH AI-Powered Global Trade Solutions • Cross-Document Verification & Risk Engine"
                )}
              </p>
            </div>
          </div>

          {/* Auth Mode Tabs */}
          <div
            className="grid grid-cols-3 text-center text-xs sm:text-sm font-semibold border-b"
            style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-bg-elevated)" }}
          >
            <button
              type="button"
              onClick={() => switchTab("login")}
              className={`py-3.5 cursor-pointer border-0 transition-colors ${
                tab === "login"
                  ? "bg-[var(--color-bg-surface)] text-[#0E8C9B] border-b-2 border-b-[#0E8C9B]"
                  : "bg-transparent text-[var(--color-ink-muted)]"
              }`}
            >
              {tText(lang, "ورود به سامانه", "Sign In")}
            </button>
            <button
              type="button"
              onClick={() => switchTab("register")}
              className={`py-3.5 cursor-pointer border-0 transition-colors ${
                tab === "register"
                  ? "bg-[var(--color-bg-surface)] text-[#0E8C9B] border-b-2 border-b-[#0E8C9B]"
                  : "bg-transparent text-[var(--color-ink-muted)]"
              }`}
            >
              {tText(lang, "درخواست اشتراک / ثبت‌نام", "Subscription / Register")}
            </button>
            <button
              type="button"
              onClick={() => switchTab("forgot")}
              className={`py-3.5 cursor-pointer border-0 transition-colors ${
                tab === "forgot"
                  ? "bg-[var(--color-bg-surface)] text-[#0E8C9B] border-b-2 border-b-[#0E8C9B]"
                  : "bg-transparent text-[var(--color-ink-muted)]"
              }`}
            >
              {tText(lang, "بازیابی گذرواژه", "Forgot Password")}
            </button>
          </div>

          <div className="p-5 sm:p-8">
            {errorMsg && (
              <div
                role="alert"
                className="mb-5 p-3.5 rounded-lg text-sm flex items-start gap-2.5"
                style={{
                  backgroundColor: "var(--color-terracotta-bg)",
                  border: "1px solid var(--color-terracotta)",
                  color: "var(--color-terracotta)",
                }}
              >
                <ShieldAlert className="w-5 h-5 shrink-0 mt-0.5" />
                <span>{errorMsg}</span>
              </div>
            )}

            {successMsg && (
              <div
                role="status"
                className="mb-5 p-3.5 rounded-lg text-sm flex items-start gap-2.5"
                style={{
                  backgroundColor: "var(--color-emerald-bg)",
                  border: "1px solid var(--color-emerald)",
                  color: "var(--color-emerald)",
                }}
              >
                <CheckCircle2 className="w-5 h-5 shrink-0 mt-0.5" />
                <span>{successMsg}</span>
              </div>
            )}

            {/* ================= LOGIN FORM ================= */}
            {tab === "login" && (
              <form onSubmit={handleLogin} className="space-y-4">
                <div>
                  <label className="block text-sm font-semibold mb-1.5">
                    {tText(lang, "نشانی ایمیل یا شماره تلفن همراه", "Email Address or Phone Number")}
                  </label>
                  <input
                    type="text"
                    value={identifier}
                    onChange={(e) => setIdentifier(e.target.value)}
                    placeholder={tText(lang, "مثال: specialist@arena-petro.ir یا +98913...", "email@company.com or +98913...")}
                    dir="ltr"
                    className="w-full px-3.5 py-2.5 rounded-lg text-sm border bg-transparent"
                    style={{ borderColor: "var(--color-border)", color: "var(--color-ink)" }}
                  />
                </div>

                <div>
                  <div className="flex items-center justify-between mb-1.5">
                    <label className="text-sm font-semibold">
                      {tText(lang, "گذرواژه", "Password")}
                    </label>
                    <button
                      type="button"
                      onClick={() => switchTab("forgot")}
                      className="text-xs font-semibold text-[#0E8C9B] hover:underline bg-transparent border-0 cursor-pointer p-0"
                    >
                      {tText(lang, "گذرواژه را فراموش کرده‌ام", "Forgot password?")}
                    </button>
                  </div>
                  <div className="relative">
                    <input
                      type={showPass ? "text" : "password"}
                      value={loginPassword}
                      onChange={(e) => setLoginPassword(e.target.value)}
                      dir="ltr"
                      className="w-full px-3.5 py-2.5 rounded-lg text-sm border bg-transparent pe-10"
                      style={{ borderColor: "var(--color-border)", color: "var(--color-ink)" }}
                    />
                    <button
                      type="button"
                      onClick={() => setShowPass((s) => !s)}
                      className="absolute inset-y-0 end-2 px-2 flex items-center bg-transparent border-0 cursor-pointer"
                      style={{ color: "var(--color-ink-muted)" }}
                      aria-label={showPass ? "Hide password" : "Show password"}
                    >
                      {showPass ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                    </button>
                  </div>
                </div>

                {requiresTotp && (
                  <div className="p-3.5 rounded-lg border" style={{ borderColor: "var(--color-gold)" }}>
                    <label className="block text-sm font-semibold mb-1.5">
                      {tText(lang, "کد احراز هویت دومرحله‌ای (TOTP)", "Two-Factor Authentication Code (TOTP)")}
                    </label>
                    <input
                      type="text"
                      maxLength={6}
                      value={totpCode}
                      onChange={(e) => setTotpCode(e.target.value)}
                      placeholder="123456"
                      dir="ltr"
                      className="w-full px-3.5 py-2 rounded-lg text-center tracking-widest font-bold border bg-transparent"
                      style={{ borderColor: "var(--color-border)" }}
                    />
                  </div>
                )}

                <button
                  type="submit"
                  disabled={submitting}
                  className="w-full py-3 px-4 font-semibold text-sm btn-turquoise flex items-center justify-center gap-2"
                >
                  <Lock className="w-4 h-4" />
                  <span>
                    {submitting
                      ? tText(lang, "در حال بررسی...", "Verifying...")
                      : tText(lang, "ورود امن به ZAGROUS", "Sign In to ZAGROUS")}
                  </span>
                </button>

                <div className="text-center text-xs pt-1">
                  <span style={{ color: "var(--color-ink-muted)" }}>
                    {tText(lang, "هنوز عضو سامانه نیستید؟ ", "Don't have an account? ")}
                  </span>
                  <button
                    type="button"
                    onClick={() => switchTab("register")}
                    className="font-semibold text-[#0E8C9B] underline bg-transparent border-0 cursor-pointer"
                  >
                    {tText(lang, "حساب ندارم — ثبت درخواست اشتراک", "Create Subscription Account")}
                  </button>
                </div>

                <GoldRosetteDivider />

                {/* Quick Demo Account Selector */}
                <div
                  className="rounded-xl p-3.5 border"
                  style={{
                    backgroundColor: "var(--color-bg-elevated)",
                    borderColor: "var(--color-border)",
                  }}
                >
                  <div className="flex items-center gap-1.5 text-xs font-semibold mb-2">
                    <Sparkles className="w-3.5 h-3.5 text-[#C9A227]" />
                    <span>
                      {tText(
                        lang,
                        "ورود سریع با حساب‌های آزمایشی آماده (رمز همه: Arena@2026!)",
                        "Quick-Fill Seeded Demo Roles (Password: Arena@2026!)"
                      )}
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {DEMO_ACCOUNTS.map((acc) => (
                      <button
                        key={acc.email}
                        type="button"
                        onClick={() => {
                          setIdentifier(acc.email);
                          setLoginPassword("Arena@2026!");
                          setErrorMsg(null);
                        }}
                        className={`text-[11px] px-2.5 py-1.5 rounded-lg border cursor-pointer transition-colors ${
                          identifier === acc.email
                            ? "bg-[#0E8C9B] text-white border-[#C9A227]"
                            : "bg-[var(--color-bg-surface)] text-[var(--color-ink)] border-[var(--color-border)] hover:border-[#0E8C9B]"
                        }`}
                      >
                        {tText(lang, acc.labelFa, acc.labelEn)}
                      </button>
                    ))}
                  </div>
                </div>
              </form>
            )}

            {/* ================= REGISTRATION FORM ================= */}
            {tab === "register" && (
              <form onSubmit={handleRegister} className="space-y-4">
                {/* Natural vs Legal Selector */}
                <div>
                  <label className="block text-sm font-semibold mb-1.5">
                    {tText(lang, "نوع شخصیت متقاضی اشتراک", "Subscriber Entity Type")}
                  </label>
                  <div className="grid grid-cols-2 gap-3">
                    <button
                      type="button"
                      onClick={() => setPersonType("natural")}
                      className={`py-2.5 px-3 rounded-lg text-sm font-semibold border cursor-pointer ${
                        personType === "natural"
                          ? "bg-[#0E8C9B] text-white border-[#C9A227]"
                          : "bg-transparent border-[var(--color-border)]"
                      }`}
                    >
                      {tText(lang, "شخص حقیقی", "Natural Person")}
                    </button>
                    <button
                      type="button"
                      onClick={() => setPersonType("legal")}
                      className={`py-2.5 px-3 rounded-lg text-sm font-semibold border cursor-pointer ${
                        personType === "legal"
                          ? "bg-[#0E8C9B] text-white border-[#C9A227]"
                          : "bg-transparent border-[var(--color-border)]"
                      }`}
                    >
                      {tText(lang, "شخص حقوقی (شرکت/سازمان)", "Legal Entity (Company)")}
                    </button>
                  </div>
                </div>

                {personType === "legal" && (
                  <div className="animate-panel-in">
                    <label className="block text-sm font-semibold mb-1">
                      {tText(lang, "نام شرکت / سازمان *", "Company / Organization Name *")}
                    </label>
                    <input
                      type="text"
                      value={orgName}
                      onChange={(e) => setOrgName(e.target.value)}
                      placeholder={tText(lang, "مثال: شرکت بازرگانی پتروشیمی اسپادانا", "e.g. Espadana Petrochemical Trading Co.")}
                      className="w-full px-3.5 py-2.5 rounded-lg text-sm border bg-transparent"
                      style={{ borderColor: "var(--color-border)" }}
                    />
                  </div>
                )}

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                  <div>
                    <label className="block text-sm font-semibold mb-1">
                      {tText(lang, "نام *", "First Name *")}
                    </label>
                    <input
                      type="text"
                      value={firstName}
                      onChange={(e) => setFirstName(e.target.value)}
                      className="w-full px-3.5 py-2 rounded-lg text-sm border bg-transparent"
                      style={{ borderColor: "var(--color-border)" }}
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-semibold mb-1">
                      {tText(lang, "نام خانوادگی *", "Last Name *")}
                    </label>
                    <input
                      type="text"
                      value={lastName}
                      onChange={(e) => setLastName(e.target.value)}
                      className="w-full px-3.5 py-2 rounded-lg text-sm border bg-transparent"
                      style={{ borderColor: "var(--color-border)" }}
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                  <div>
                    <label className="block text-sm font-semibold mb-1">
                      {tText(lang, "شماره پاسپورت / کد ملی *", "Passport No. / National ID *")}
                    </label>
                    <input
                      type="text"
                      dir="ltr"
                      value={nationalId}
                      onChange={(e) => setNationalId(e.target.value)}
                      placeholder="A1234567 / 1270984512"
                      className="w-full px-3.5 py-2 rounded-lg text-sm border bg-transparent"
                      style={{ borderColor: "var(--color-border)" }}
                    />
                    <span className="text-[11px]" style={{ color: "var(--color-ink-muted)" }}>
                      {tText(lang, "حداقل ۶ نویسه (حروف و عدد) — ذخیره رمزنگاری‌شده", "Min 6 alphanumeric chars — encrypted at rest")}
                    </span>
                  </div>

                  <div>
                    <label className="block text-sm font-semibold mb-1">
                      {tText(lang, "تلفن همراه (با کد کشور) *", "Phone Number (with Country Code) *")}
                    </label>
                    <div className="flex gap-1.5" dir="ltr">
                      <select
                        value={countryCode}
                        onChange={(e) => setCountryCode(e.target.value)}
                        className="px-2 py-2 rounded-lg text-sm border"
                        style={{
                          borderColor: "var(--color-border)",
                          backgroundColor: "var(--color-bg-surface)",
                          color: "var(--color-ink)",
                        }}
                      >
                        <option value="+98">+98 (IR)</option>
                        <option value="+971">+971 (AE)</option>
                        <option value="+90">+90 (TR)</option>
                        <option value="+31">+31 (NL)</option>
                        <option value="+44">+44 (UK)</option>
                        <option value="+86">+86 (CN)</option>
                      </select>
                      <input
                        type="tel"
                        value={phone}
                        onChange={(e) => setPhone(e.target.value)}
                        placeholder="9123456789"
                        className="flex-1 px-3 py-2 rounded-lg text-sm border bg-transparent"
                        style={{ borderColor: "var(--color-border)" }}
                      />
                    </div>
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                  <div>
                    <label className="block text-sm font-semibold mb-1">
                      {tText(lang, "نشانی ایمیل *", "Email Address *")}
                    </label>
                    <input
                      type="email"
                      dir="ltr"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="name@company.ir"
                      className="w-full px-3.5 py-2 rounded-lg text-sm border bg-transparent"
                      style={{ borderColor: "var(--color-border)" }}
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-semibold mb-1">
                      {tText(lang, "گذرواژه (حداقل ۸ نویسه) *", "Password (min 8 chars) *")}
                    </label>
                    <input
                      type="password"
                      dir="ltr"
                      value={regPassword}
                      onChange={(e) => setRegPassword(e.target.value)}
                      className="w-full px-3.5 py-2 rounded-lg text-sm border bg-transparent"
                      style={{ borderColor: "var(--color-border)" }}
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-semibold mb-1">
                    {tText(lang, "حوزه فعالیت بازرگانی *", "Primary Activity Sector *")}
                  </label>
                  <select
                    value={sector}
                    onChange={(e) => setSector(e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-lg text-sm border"
                    style={{
                      borderColor: "var(--color-border)",
                      backgroundColor: "var(--color-bg-surface)",
                      color: "var(--color-ink)",
                    }}
                  >
                    {Object.entries(SECTOR_LABELS).map(([key, lbl]) => (
                      <option key={key} value={key}>
                        {lang === "fa" ? lbl.fa : lbl.en}
                      </option>
                    ))}
                  </select>
                </div>

                {/* Consultation Request Toggle */}
                <div
                  className="p-3.5 rounded-xl border space-y-3"
                  style={{
                    backgroundColor: "var(--color-bg-elevated)",
                    borderColor: wantsConsultation ? "var(--color-turquoise)" : "var(--color-border)",
                  }}
                >
                  <label className="flex items-start gap-2.5 cursor-pointer text-sm font-semibold">
                    <input
                      type="checkbox"
                      checked={wantsConsultation}
                      onChange={(e) => setWantsConsultation(e.target.checked)}
                      className="mt-1 accent-[#0E8C9B] w-4 h-4"
                    />
                    <span>
                      {tText(
                        lang,
                        "مشاوره می‌خواهم (مشاوره تخصصی خرید و فروش کالا در صنایع نفت، گاز و پتروشیمی)",
                        "I would like expert trade consultation (Oil, Gas & Petrochemical commodity advisory)"
                      )}
                    </span>
                  </label>

                  {wantsConsultation && (
                    <div className="space-y-2.5 pt-1 animate-panel-in">
                      <div>
                        <label className="block text-xs font-semibold mb-1">
                          {tText(lang, "موضوع مشاوره (الزامی) *", "Consultation Topic (Required) *")}
                        </label>
                        <input
                          type="text"
                          value={consultationTopic}
                          onChange={(e) => setConsultationTopic(e.target.value)}
                          placeholder={tText(
                            lang,
                            "مثال: بررسی شرایط تحویل CFR و اعتبار اسنادی صادرات پلی‌اتیلن",
                            "e.g. CFR Incoterms & LC structuring for Polyethylene export"
                          )}
                          className="w-full px-3 py-2 rounded-lg text-sm border bg-[var(--color-bg-surface)]"
                          style={{ borderColor: "var(--color-border)" }}
                        />
                      </div>
                      <div>
                        <label className="block text-xs font-semibold mb-1">
                          {tText(lang, "توضیحات تکمیلی (اختیاری)", "Additional Details (Optional)")}
                        </label>
                        <textarea
                          rows={2}
                          value={consultationDetails}
                          onChange={(e) => setConsultationDetails(e.target.value)}
                          className="w-full px-3 py-2 rounded-lg text-sm border bg-[var(--color-bg-surface)]"
                          style={{ borderColor: "var(--color-border)" }}
                        />
                      </div>
                    </div>
                  )}
                </div>

                <label className="flex items-center gap-2.5 cursor-pointer text-xs sm:text-sm">
                  <input
                    type="checkbox"
                    checked={acceptedTerms}
                    onChange={(e) => setAcceptedTerms(e.target.checked)}
                    className="accent-[#0E8C9B] w-4 h-4"
                  />
                  <span>
                    {tText(
                      lang,
                      "شرایط استفاده، قوانین محرمانگی اسناد تجاری و سیاست حریم خصوصی ZAGROUS را می‌پذیرم.",
                      "I accept the ZAGROUS Terms of Use, Trade Document Confidentiality & Privacy Policy."
                    )}
                  </span>
                </label>

                <button
                  type="submit"
                  disabled={submitting}
                  className="w-full py-3 px-4 font-semibold text-sm btn-turquoise flex items-center justify-center gap-2"
                >
                  <UserCheck className="w-4 h-4" />
                  <span>
                    {submitting
                      ? tText(lang, "در حال ثبت درخواست...", "Submitting...")
                      : tText(lang, "ثبت‌نام و ارسال درخواست اشتراک", "Register & Submit Subscription")}
                  </span>
                </button>
              </form>
            )}

            {/* ================= FORGOT / RESET PASSWORD ================= */}
            {tab === "forgot" && (
              <div className="space-y-4">
                {!resetStage ? (
                  <form onSubmit={handleForgotSubmit} className="space-y-4">
                    <p className="text-sm m-0" style={{ color: "var(--color-ink-muted)" }}>
                      {tText(
                        lang,
                        "نشانی ایمیل خود را وارد کنید تا لینک یک‌بارمصرف بازیابی گذرواژه (با اعتبار ۳۰ دقیقه) برایتان ارسال شود.",
                        "Enter your registered email to receive a single-use password reset token valid for 30 minutes."
                      )}
                    </p>
                    <div>
                      <label className="block text-sm font-semibold mb-1.5">
                        {tText(lang, "نشانی ایمیل", "Email Address")}
                      </label>
                      <input
                        type="email"
                        dir="ltr"
                        required
                        value={forgotEmail}
                        onChange={(e) => setForgotEmail(e.target.value)}
                        placeholder="user@company.ir"
                        className="w-full px-3.5 py-2.5 rounded-lg text-sm border bg-transparent"
                        style={{ borderColor: "var(--color-border)" }}
                      />
                    </div>
                    <button
                      type="submit"
                      disabled={submitting}
                      className="w-full py-3 px-4 font-semibold text-sm btn-turquoise flex items-center justify-center gap-2"
                    >
                      <KeyRound className="w-4 h-4" />
                      <span>
                        {tText(lang, "ارسال لینک بازیابی یک‌بارمصرف", "Send Single-Use Reset Link")}
                      </span>
                    </button>
                  </form>
                ) : (
                  <form onSubmit={handleResetSubmit} className="space-y-4 animate-panel-in">
                    <div>
                      <label className="block text-sm font-semibold mb-1">
                        {tText(lang, "توکن بازیابی یک‌بارمصرف (۳۰ دقیقه‌ای)", "One-Time Reset Token")}
                      </label>
                      <input
                        type="text"
                        dir="ltr"
                        required
                        value={resetToken}
                        onChange={(e) => setResetToken(e.target.value)}
                        className="w-full px-3.5 py-2 rounded-lg text-sm border bg-transparent font-mono"
                        style={{ borderColor: "var(--color-border)" }}
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-semibold mb-1">
                        {tText(lang, "گذرواژه جدید (حداقل ۸ نویسه)", "New Password (min 8 chars)")}
                      </label>
                      <input
                        type="password"
                        dir="ltr"
                        required
                        value={newPassword}
                        onChange={(e) => setNewPassword(e.target.value)}
                        className="w-full px-3.5 py-2 rounded-lg text-sm border bg-transparent"
                        style={{ borderColor: "var(--color-border)" }}
                      />
                    </div>
                    <button
                      type="submit"
                      disabled={submitting}
                      className="w-full py-3 px-4 font-semibold text-sm btn-turquoise"
                    >
                      {tText(lang, "ثبت گذرواژه جدید", "Save New Password")}
                    </button>
                  </form>
                )}
              </div>
            )}
          </div>
        </GirihTileFrame>
      </div>

      <div className="text-center text-xs mt-6 opacity-75">
        {tText(
          lang,
          "طراحی الهام‌گرفته از کاشی‌کاری میدان نقش جهان اصفهان • امنیت سطح سازمانی با رمزنگاری Argon2 و AES-Fernet",
          "Naqsh-e Jahan Turquoise Design System • Enterprise Security with Argon2 & AES-Fernet Encryption"
        )}
      </div>
    </div>
  );
};
