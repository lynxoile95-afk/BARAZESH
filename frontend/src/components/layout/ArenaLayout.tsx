import React, { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import {
  Bell,
  FolderKanban,
  Globe,
  LogOut,
  Menu,
  MessageSquareQuote,
  Moon,
  Monitor,
  Scale,
  ShieldCheck,
  Sun,
  UserCircle2,
  X,
} from "lucide-react";
import { ArenaLogo, EslimiCorner, MuqarnasTrim } from "../motifs/IsfahanMotifs";
import { useThemeLanguage, ThemeMode } from "../../context/ThemeLanguageContext";
import { useAuth } from "../../context/AuthContext";
import { formatDate, localizeDigits } from "../../i18n/formatters";
import { ROLE_LABELS, tText } from "../../i18n/translations";

export const ArenaLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { lang, toggleLang, themeMode, setThemeMode } = useThemeLanguage();
  const { user, notifications, logout, markAllNotificationsRead } = useAuth();
  const navigate = useNavigate();

  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);

  const cycleTheme = () => {
    const order: ThemeMode[] = ["light", "dark", "system"];
    const next = order[(order.indexOf(themeMode) + 1) % order.length];
    setThemeMode(next);
  };

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  const navItems = [
    {
      to: "/cases",
      labelFa: "پرونده‌های بازرگانی",
      labelEn: "Trade Cases",
      icon: <FolderKanban className="w-4 h-4" />,
      show: true,
    },
    {
      to: "/consultations",
      labelFa: "مشاوره",
      labelEn: "Consultation",
      icon: <MessageSquareQuote className="w-4 h-4" />,
      show: true,
    },
    {
      to: "/account",
      labelFa: "حساب من",
      labelEn: "My Account",
      icon: <UserCircle2 className="w-4 h-4" />,
      show: true,
    },
    {
      to: "/admin/rules",
      labelFa: "مدیریت قوانین",
      labelEn: "Rule Engine",
      icon: <Scale className="w-4 h-4" />,
      show: user?.role === "admin" || user?.role === "specialist",
    },
    {
      to: "/admin/subscriptions",
      labelFa: "اشتراک‌ها و حسابرسی",
      labelEn: "Subscriptions & Audit",
      icon: <ShieldCheck className="w-4 h-4" />,
      show: user?.role === "admin",
    },
  ].filter((item) => item.show);

  return (
    <div className="min-h-screen flex flex-col relative">
      {/* Top Architectural Navigation Bar */}
      <header
        className="sticky top-0 z-40 text-white shadow-lg"
        style={{ backgroundColor: "var(--color-lapis-deep)" }}
      >
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-3">
          {/* Brand Logo */}
          <Link to="/cases" className="flex items-center gap-3 no-underline text-white group">
            <ArenaLogo size={42} />
            <div className="leading-tight">
              <div className="flex items-center gap-2">
                <span className="font-bold tracking-wider text-base sm:text-lg text-[#F6EFDF]">
                  ZAGROUS
                </span>
                <span
                  className="text-[10px] px-2 py-0.5 rounded-full font-semibold tracking-wider"
                  style={{
                    backgroundColor: "rgba(201, 162, 39, 0.22)",
                    border: "1px solid rgba(201, 162, 39, 0.75)",
                    color: "#F6EFDF",
                  }}
                >
                  BARAZESH
                </span>
              </div>
              <p className="m-0 text-[11px] text-[#BFD2E8] hidden sm:block">
                {tText(
                  lang,
                  "راهکارهای هوشمند تجارت جهانی • پرونده هوشمند بازرگانی",
                  "AI-Powered Global Trade Solutions • Smart Trade Folder"
                )}
              </p>
            </div>
          </Link>

          {/* Main Desktop Navigation */}
          <nav className="hidden lg:flex items-center gap-1.5" aria-label="Main Navigation">
            {navItems.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  `flex items-center gap-2 px-3.5 py-2 rounded-lg text-sm font-semibold no-underline transition-colors ${
                    isActive
                      ? "bg-[#0E8C9B] text-white shadow-sm border border-[#C9A227]/60"
                      : "text-[#DCE7F5] hover:bg-white/10"
                  }`
                }
              >
                {item.icon}
                <span>{tText(lang, item.labelFa, item.labelEn)}</span>
              </NavLink>
            ))}
          </nav>

          {/* Right Action Controls */}
          <div className="flex items-center gap-2">
            {/* Language Switcher */}
            <button
              type="button"
              onClick={toggleLang}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-white/10 hover:bg-white/20 text-[#F6EFDF] border border-white/15 cursor-pointer"
              title={tText(lang, "تغییر زبان به انگلیسی", "Switch to Persian")}
            >
              <Globe className="w-3.5 h-3.5 text-[#3CC4CF]" />
              <span>{lang === "fa" ? "EN" : "فا"}</span>
            </button>

            {/* Theme Mode Switcher (Light / Dark / System) */}
            <button
              type="button"
              onClick={cycleTheme}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-white/10 hover:bg-white/20 text-[#F6EFDF] border border-white/15 cursor-pointer"
              title={tText(
                lang,
                `حالت نمایش: ${themeMode === "light" ? "روشن" : themeMode === "dark" ? "تیره" : "سیستم"}`,
                `Theme: ${themeMode}`
              )}
            >
              {themeMode === "light" && <Sun className="w-3.5 h-3.5 text-[#C9A227]" />}
              {themeMode === "dark" && <Moon className="w-3.5 h-3.5 text-[#3CC4CF]" />}
              {themeMode === "system" && <Monitor className="w-3.5 h-3.5 text-[#F6EFDF]" />}
            </button>

            {/* Notifications Bell */}
            {user && (
              <div className="relative">
                <button
                  type="button"
                  onClick={() => setNotifOpen((o) => !o)}
                  className="relative p-2 rounded-lg bg-white/10 hover:bg-white/20 text-[#F6EFDF] border border-white/15 cursor-pointer"
                  aria-label={tText(lang, "اعلان‌ها", "Notifications")}
                >
                  <Bell className="w-4 h-4" />
                  {user.unread_notifications > 0 && (
                    <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full text-[10px] font-bold flex items-center justify-center bg-[#A8452A] text-white border border-[#F6EFDF]">
                      {localizeDigits(user.unread_notifications, lang)}
                    </span>
                  )}
                </button>

                {notifOpen && (
                  <div
                    className={`absolute mt-2 w-80 sm:w-96 rounded-xl shadow-2xl overflow-hidden z-50 animate-panel-in ${
                      lang === "fa" ? "left-0" : "right-0"
                    }`}
                    style={{
                      backgroundColor: "var(--color-bg-surface)",
                      border: "1px solid var(--color-gold)",
                      color: "var(--color-ink)",
                    }}
                  >
                    <div
                      className="px-4 py-3 flex items-center justify-between text-white"
                      style={{ backgroundColor: "var(--color-lapis)" }}
                    >
                      <span className="font-semibold text-sm">
                        {tText(lang, "صندوق اعلان‌ها و ایمیل‌های سامانه", "Notifications & System Outbox")}
                      </span>
                      <button
                        type="button"
                        onClick={markAllNotificationsRead}
                        className="text-xs underline text-[#3CC4CF] cursor-pointer bg-transparent border-0"
                      >
                        {tText(lang, "خوانده‌شدن همه", "Mark all read")}
                      </button>
                    </div>
                    <MuqarnasTrim />
                    <div className="max-h-80 overflow-y-auto divide-y divide-[var(--color-border)]">
                      {notifications.length === 0 ? (
                        <div className="p-5 text-center text-sm" style={{ color: "var(--color-ink-muted)" }}>
                          {tText(lang, "اعلان جدیدی وجود ندارد.", "No notifications yet.")}
                        </div>
                      ) : (
                        notifications.map((n) => (
                          <div
                            key={n.id}
                            onClick={() => {
                              setNotifOpen(false);
                              if (n.link_url) navigate(n.link_url);
                            }}
                            className={`p-3.5 text-xs cursor-pointer transition-colors hover:bg-black/5 ${
                              !n.is_read ? "border-r-4 border-r-[#0E8C9B]" : ""
                            }`}
                          >
                            <div className="flex items-center justify-between gap-2 mb-1">
                              <span className="font-semibold" style={{ color: "var(--color-ink)" }}>
                                {lang === "fa" ? n.title_fa : n.title_en}
                              </span>
                              <span
                                className="text-[10px] px-1.5 py-0.5 rounded uppercase"
                                style={{
                                  backgroundColor: "var(--color-bg-elevated)",
                                  color: "var(--color-ink-muted)",
                                }}
                              >
                                {n.channel}
                              </span>
                            </div>
                            <p className="m-0 leading-relaxed" style={{ color: "var(--color-ink-muted)" }}>
                              {lang === "fa" ? n.body_fa : n.body_en}
                            </p>
                            <div className="mt-1 text-[10px] opacity-75">
                              {formatDate(n.created_at, lang, true)}
                            </div>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* User Badge & Logout */}
            {user && (
              <div className="hidden sm:flex items-center gap-2 pl-1">
                <div className="text-xs leading-tight text-end">
                  <div className="font-semibold text-[#F6EFDF]">{user.full_name}</div>
                  <div className="text-[10px] text-[#3CC4CF]">
                    {ROLE_LABELS[user.role]
                      ? tText(lang, ROLE_LABELS[user.role].fa, ROLE_LABELS[user.role].en)
                      : user.role}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="p-2 rounded-lg bg-white/10 hover:bg-[#A8452A] text-white transition-colors cursor-pointer border border-white/15"
                  title={tText(lang, "خروج از حساب", "Sign Out")}
                >
                  <LogOut className="w-4 h-4" />
                </button>
              </div>
            )}

            {/* Mobile Hamburger */}
            <button
              type="button"
              onClick={() => setMobileMenuOpen((m) => !m)}
              className="lg:hidden p-2 rounded-lg bg-white/10 text-white border border-white/15 cursor-pointer"
              aria-label="Toggle Menu"
            >
              {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {/* Muqarnas scalloped edge beneath the top bar */}
        <MuqarnasTrim />

        {/* Mobile Drawer */}
        {mobileMenuOpen && (
          <div className="lg:hidden px-4 pt-2 pb-4 space-y-1.5 border-t border-white/15 bg-[#0E224D]">
            {navItems.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setMobileMenuOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-2.5 px-3 py-2.5 rounded-lg text-sm font-semibold no-underline ${
                    isActive ? "bg-[#0E8C9B] text-white" : "text-[#DCE7F5]"
                  }`
                }
              >
                {item.icon}
                <span>{tText(lang, item.labelFa, item.labelEn)}</span>
              </NavLink>
            ))}
            {user && (
              <button
                type="button"
                onClick={handleLogout}
                className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-lg text-sm font-semibold text-white bg-[#A8452A]/85 border-0 cursor-pointer"
              >
                <LogOut className="w-4 h-4" />
                <span>{tText(lang, "خروج از سامانه", "Sign Out")}</span>
              </button>
            )}
          </div>
        )}
      </header>

      {/* Decorative Corner Arabesques outside main text reading plane */}
      <div className="relative flex-1">
        <EslimiCorner className="fixed top-20 right-2 z-0" />
        <EslimiCorner flipX className="fixed top-20 left-2 z-0" />

        <main className="relative z-10 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8">
          {children}
        </main>
      </div>

      <footer
        className="mt-auto py-4 px-4 text-center text-xs border-t"
        style={{
          borderColor: "var(--color-border)",
          color: "var(--color-ink-muted)",
          backgroundColor: "var(--color-bg-surface)",
        }}
      >
        {tText(
          lang,
          "پلتفرم هوشمند بازرگانی جهانی ZAGROUS BARAZESH — ماژول پرونده هوشمند تجاری (Smart Trade Folder)",
          "ZAGROUS BARAZESH AI-Powered Global Trade Solutions — Smart Trade Folder Engine"
        )}
      </footer>
    </div>
  );
};
