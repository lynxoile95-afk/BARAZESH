import React, { useEffect, useState } from "react";
import { Save, Scale } from "lucide-react";
import { MihrabBanner } from "../components/motifs/IsfahanMotifs";
import { useThemeLanguage } from "../context/ThemeLanguageContext";
import { useAuth } from "../context/AuthContext";
import { ApiError, apiFetch } from "../api/client";
import { localizeDigits } from "../i18n/formatters";
import { tText } from "../i18n/translations";

export const RulesAdminPage: React.FC = () => {
  const { lang } = useThemeLanguage();
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";

  const [rules, setRules] = useState<any[]>([]);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<any[]>("/api/rules")
      .then(setRules)
      .catch(() => setRules([]));
  }, []);

  const updateLocalRule = (idx: number, patch: Record<string, any>) => {
    setRules((prev) => prev.map((r, i) => (i === idx ? { ...r, ...patch } : r)));
  };

  const handleSaveAll = async () => {
    setSaving(true);
    setMsg(null);
    try {
      const updated = await apiFetch<any[]>("/api/rules", {
        method: "PUT",
        body: JSON.stringify(rules),
      });
      setRules(updated);
      setMsg(
        tText(
          lang,
          "قوانین تطبیق، تلرانس‌ها و وزن‌های ریسک ذخیره شدند و تمام پرونده‌های باز به‌طور خودکار بازمحاسبه گردیدند.",
          "Dynamic rules, tolerances, and risk weights saved; all open cases recalculated."
        )
      );
    } catch (err) {
      setMsg(err instanceof ApiError ? err.localized(lang) : "Failed to save rules");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <MihrabBanner
        badge={tText(lang, "موتور قوانین پویا (JSON / DB Rule Engine)", "Dynamic Rule Engine")}
        title={tText(
          lang,
          "مدیریت قوانین تطبیق اسناد، تلرانس مجاز و وزن‌های امتیاز ریسک",
          "Cross-Document Rule Engine & Tolerance Configuration"
        )}
        subtitle={tText(
          lang,
          "هیچ قانونی در کد سخت‌کد (Hard-code) نشده است. تغییر تلرانس یا وزن ریسک بلافاصله روی ارزیابی پرونده‌ها اعمال می‌شود.",
          "All verification rules, percentage tolerances, severities, and risk weights are database-driven."
        )}
        actions={
          isAdmin ? (
            <button
              type="button"
              disabled={saving}
              onClick={handleSaveAll}
              className="btn-turquoise px-4 py-2.5 text-sm font-semibold inline-flex items-center gap-2"
            >
              <Save className="w-4 h-4" />
              <span>
                {saving
                  ? tText(lang, "در حال ذخیره و بازمحاسبه...", "Saving...")
                  : tText(lang, "ذخیره قوانین و بازمحاسبه پرونده‌ها", "Save Rules & Recalculate")}
              </span>
            </button>
          ) : undefined
        }
      />

      {msg && (
        <div
          className="p-3.5 rounded-xl text-sm font-semibold"
          style={{ backgroundColor: "var(--color-emerald-bg)", color: "var(--color-emerald)" }}
        >
          {msg}
        </div>
      )}

      <div className="space-y-4">
        {rules.map((r, idx) => (
          <div key={r.code} className="arena-card p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <Scale className="w-5 h-5 text-[#0E8C9B]" />
                <div>
                  <h3 className="text-sm sm:text-base font-bold m-0">
                    {lang === "fa" ? r.name_fa : r.name_en}
                  </h3>
                  <span className="text-[11px] font-mono opacity-70">{r.code}</span>
                </div>
              </div>

              <label className="inline-flex items-center gap-2 text-xs font-bold cursor-pointer">
                <input
                  type="checkbox"
                  disabled={!isAdmin}
                  checked={r.is_active}
                  onChange={(e) => updateLocalRule(idx, { is_active: e.target.checked })}
                  className="accent-[#0E8C9B] w-4 h-4"
                />
                <span>{r.is_active ? tText(lang, "فعال", "Active") : tText(lang, "غیرفعال", "Disabled")}</span>
              </label>
            </div>

            <p className="m-0 text-xs" style={{ color: "var(--color-ink-muted)" }}>
              {lang === "fa" ? r.description_fa : r.description_en}
            </p>

            <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 pt-2 text-xs">
              <div className="p-2.5 rounded-lg" style={{ backgroundColor: "var(--color-bg-elevated)" }}>
                <label className="block font-semibold mb-1">
                  {tText(lang, "نوع مقایسه", "Comparison Mode")}
                </label>
                <span className="font-mono">{r.comparison_type}</span>
              </div>

              <div className="p-2.5 rounded-lg" style={{ backgroundColor: "var(--color-bg-elevated)" }}>
                <label className="block font-semibold mb-1">
                  {tText(lang, "تلرانس مجاز (درصد)", "Tolerance (%)")}
                </label>
                <input
                  type="number"
                  step="0.1"
                  min="0"
                  max="50"
                  disabled={!isAdmin}
                  dir="ltr"
                  value={Number((r.tolerance * 100).toFixed(2))}
                  onChange={(e) =>
                    updateLocalRule(idx, { tolerance: Math.max(0, Number(e.target.value) / 100) })
                  }
                  className="w-full px-2.5 py-1 rounded border bg-[var(--color-bg-surface)] font-mono"
                  style={{ borderColor: "var(--color-border)" }}
                />
              </div>

              <div className="p-2.5 rounded-lg" style={{ backgroundColor: "var(--color-bg-elevated)" }}>
                <label className="block font-semibold mb-1">
                  {tText(lang, "شدت مغایرت", "Severity")}
                </label>
                <select
                  disabled={!isAdmin}
                  value={r.severity}
                  onChange={(e) => updateLocalRule(idx, { severity: e.target.value })}
                  className="w-full px-2 py-1 rounded border"
                  style={{
                    borderColor: "var(--color-border)",
                    backgroundColor: "var(--color-bg-surface)",
                    color: "var(--color-ink)",
                  }}
                >
                  <option value="critical">{tText(lang, "بحرانی (Critical)", "Critical")}</option>
                  <option value="major">{tText(lang, "مهم (Major)", "Major")}</option>
                  <option value="minor">{tText(lang, "جزئی (Minor)", "Minor")}</option>
                </select>
              </div>

              <div className="p-2.5 rounded-lg" style={{ backgroundColor: "var(--color-bg-elevated)" }}>
                <label className="block font-semibold mb-1">
                  {tText(
                    lang,
                    `وزن امتیاز ریسک (+${localizeDigits(r.risk_weight, lang)})`,
                    `Risk Score Weight (+${r.risk_weight})`
                  )}
                </label>
                <input
                  type="number"
                  min="0"
                  max="100"
                  disabled={!isAdmin}
                  dir="ltr"
                  value={r.risk_weight}
                  onChange={(e) => updateLocalRule(idx, { risk_weight: Number(e.target.value) })}
                  className="w-full px-2.5 py-1 rounded border bg-[var(--color-bg-surface)] font-mono"
                  style={{ borderColor: "var(--color-border)" }}
                />
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
