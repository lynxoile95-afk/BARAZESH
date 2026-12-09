export type Lang = "fa" | "en";

const EN_TO_FA_MAP: Record<string, string> = {
  "0": "۰",
  "1": "۱",
  "2": "۲",
  "3": "۳",
  "4": "۴",
  "5": "۵",
  "6": "۶",
  "7": "۷",
  "8": "۸",
  "9": "۹",
};

export function toPersianDigits(input: string | number | null | undefined): string {
  if (input === null || input === undefined) return "";
  return String(input).replace(/[0-9]/g, (d) => EN_TO_FA_MAP[d] ?? d);
}

export function localizeDigits(input: string | number | null | undefined, lang: Lang): string {
  if (input === null || input === undefined) return "";
  const s = String(input);
  return lang === "fa" ? toPersianDigits(s) : s;
}

export function formatNumber(val: number | null | undefined, lang: Lang): string {
  if (val === null || val === undefined || Number.isNaN(val)) return "—";
  const formatted = new Intl.NumberFormat(lang === "fa" ? "fa-IR" : "en-US", {
    maximumFractionDigits: 2,
  }).format(val);
  return lang === "fa" ? toPersianDigits(formatted) : formatted;
}

/**
 * Formats ISO date strings into Solar Hijri (Shamsi) when lang === "fa",
 * and Gregorian YYYY-MM-DD when lang === "en".
 */
export function formatDate(isoOrDate: string | Date | null | undefined, lang: Lang, withTime = false): string {
  if (!isoOrDate) return "—";
  const dt = typeof isoOrDate === "string" ? new Date(isoOrDate) : isoOrDate;
  if (Number.isNaN(dt.getTime())) return String(isoOrDate);

  if (lang === "fa") {
    const opts: Intl.DateTimeFormatOptions = {
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      ...(withTime ? { hour: "2-digit", minute: "2-digit", hour12: false } : {}),
    };
    return toPersianDigits(new Intl.DateTimeFormat("fa-IR-u-ca-persian", opts).format(dt));
  }

  const yyyy = dt.getFullYear();
  const mm = String(dt.getMonth() + 1).padStart(2, "0");
  const dd = String(dt.getDate()).padStart(2, "0");
  if (!withTime) return `${yyyy}-${mm}-${dd}`;
  const hh = String(dt.getHours()).padStart(2, "0");
  const min = String(dt.getMinutes()).padStart(2, "0");
  return `${yyyy}-${mm}-${dd} ${hh}:${min}`;
}
