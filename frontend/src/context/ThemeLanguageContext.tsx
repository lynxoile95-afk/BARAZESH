import React, { createContext, useContext, useEffect, useState } from "react";
import { Lang } from "../i18n/formatters";

export type ThemeMode = "light" | "dark" | "system";

interface ThemeLanguageContextValue {
  lang: Lang;
  dir: "rtl" | "ltr";
  setLang: (lang: Lang) => void;
  toggleLang: () => void;
  themeMode: ThemeMode;
  resolvedTheme: "light" | "dark";
  setThemeMode: (mode: ThemeMode) => void;
}

const ThemeLanguageContext = createContext<ThemeLanguageContextValue | undefined>(undefined);

function safeGetItem(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function safeSetItem(key: string, val: string): void {
  try {
    localStorage.setItem(key, val);
  } catch {
    // ignore in restricted third-party iframes
  }
}

export const ThemeLanguageProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [lang, setLangState] = useState<Lang>(() => {
    const saved = safeGetItem("arena_lang");
    return saved === "en" ? "en" : "fa";
  });

  const [themeMode, setThemeModeState] = useState<ThemeMode>(() => {
    const saved = safeGetItem("arena_theme") as ThemeMode | null;
    return saved === "light" || saved === "dark" || saved === "system" ? saved : "system";
  });

  const [systemDark, setSystemDark] = useState<boolean>(() =>
    typeof window !== "undefined" && window.matchMedia
      ? window.matchMedia("(prefers-color-scheme: dark)").matches
      : false
  );

  useEffect(() => {
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const handler = (e: MediaQueryListEvent) => setSystemDark(e.matches);
    mq.addEventListener("change", handler);
    return () => mq.removeEventListener("change", handler);
  }, []);

  const resolvedTheme: "light" | "dark" =
    themeMode === "system" ? (systemDark ? "dark" : "light") : themeMode;

  const dir: "rtl" | "ltr" = lang === "fa" ? "rtl" : "ltr";

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = dir;
    safeSetItem("arena_lang", lang);
  }, [lang, dir]);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", resolvedTheme);
    safeSetItem("arena_theme", themeMode);
  }, [themeMode, resolvedTheme]);

  const setLang = (next: Lang) => setLangState(next);
  const toggleLang = () => setLangState((prev) => (prev === "fa" ? "en" : "fa"));
  const setThemeMode = (mode: ThemeMode) => setThemeModeState(mode);

  return (
    <ThemeLanguageContext.Provider
      value={{
        lang,
        dir,
        setLang,
        toggleLang,
        themeMode,
        resolvedTheme,
        setThemeMode,
      }}
    >
      {children}
    </ThemeLanguageContext.Provider>
  );
};

export function useThemeLanguage(): ThemeLanguageContextValue {
  const ctx = useContext(ThemeLanguageContext);
  if (!ctx) throw new Error("useThemeLanguage must be used within ThemeLanguageProvider");
  return ctx;
}
