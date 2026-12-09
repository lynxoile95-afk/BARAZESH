import { Lang } from "./formatters";

export const SECTOR_LABELS: Record<string, { fa: string; en: string }> = {
  oil: { fa: "نفت خام و فرآورده‌های نفتی", en: "Crude Oil & Petroleum Products" },
  gas: { fa: "گاز طبیعی و میعانات گازی", en: "Natural Gas & Condensates" },
  petrochemical: { fa: "پتروشیمی و پلیمرها", en: "Petrochemicals & Polymers" },
  commodity_trading: { fa: "بازرگانی عمومی کالا", en: "Commodity Trading" },
  logistics: { fa: "حمل‌ونقل دریایی و لجستیک", en: "Maritime & Logistics" },
  other: { fa: "سایر صنایع وابسته", en: "Other Related Industries" },
};

export const CASE_STATUS_LABELS: Record<string, { fa: string; en: string }> = {
  draft: { fa: "پیش‌نویس", en: "Draft" },
  under_review: { fa: "در حال بررسی", en: "Under Review" },
  has_issues: { fa: "دارای مشکل", en: "Has Issues" },
  ready_to_submit: { fa: "آماده ارسال", en: "Ready to Submit" },
  closed: { fa: "بسته‌شده", en: "Closed" },
};

export const RISK_LEVEL_LABELS: Record<string, { fa: string; en: string }> = {
  low: { fa: "ریسک کم", en: "Low Risk" },
  medium: { fa: "ریسک متوسط", en: "Medium Risk" },
  high: { fa: "ریسک بالا", en: "High Risk" },
};

export const ROLE_LABELS: Record<string, { fa: string; en: string }> = {
  admin: { fa: "مدیر ZAGROUS", en: "ZAGROUS Admin" },
  specialist: { fa: "کارشناس بازرگانی", en: "Trade Specialist" },
  advisor: { fa: "مشاور ZAGROUS", en: "ZAGROUS Advisor" },
  user: { fa: "کاربر بازرگانی", en: "Trade Member" },
};

export const SUBSCRIPTION_LABELS: Record<string, { fa: string; en: string }> = {
  pending: { fa: "در انتظار تأیید", en: "Pending Approval" },
  approved: { fa: "تأییدشده (فعال)", en: "Approved (Active)" },
  rejected: { fa: "نیازمند اصلاح / ردشده", en: "Declined / Needs Update" },
};

export const CONSULTATION_STATUS_LABELS: Record<string, { fa: string; en: string }> = {
  new: { fa: "جدید", en: "New" },
  in_review: { fa: "در حال بررسی", en: "In Review" },
  answered: { fa: "پاسخ‌داده‌شده", en: "Answered" },
};

export const DEADLINE_STATUS_LABELS: Record<string, { fa: string; en: string }> = {
  completed: { fa: "انجام‌شده", en: "Completed" },
  pending: { fa: "در انتظار", en: "Pending" },
  approaching: { fa: "نزدیک به مهلت", en: "Approaching Deadline" },
  has_issue: { fa: "دارای مشکل / تأخیر", en: "Has Issue / Overdue" },
};

export const DOC_TYPE_OPTIONS: Array<{ value: string; fa: string; en: string }> = [
  { value: "invoice", fa: "فاکتور تجاری (Invoice)", en: "Commercial Invoice" },
  { value: "packing_list", fa: "لیست عدل‌بندی (Packing List)", en: "Packing List" },
  { value: "bill_of_lading", fa: "بارنامه حمل (Bill of Lading)", en: "Bill of Lading" },
  { value: "contract", fa: "قرارداد خرید و فروش", en: "Sales Contract" },
  { value: "permit", fa: "مجوز / اظهارنامه گمرکی", en: "Customs Permit / Declaration" },
];

export function tText(lang: Lang, fa: string, en: string): string {
  return lang === "fa" ? fa : en;
}
