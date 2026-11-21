export const PLAN_NAMES = { starter: "Starter", growth: "Growth", pro: "Pro", business: "Business", premium: "Legacy Premium" };
export const CATEGORY_LABELS = { paid: "Paid", trial: "Trial", expired: "Expired", exempt: "Internal", suspended: "Suspended", other: "Other" };
export const CATEGORY_TONES = { paid: "teal", trial: "amber", expired: "red", exempt: "teal", suspended: "red", other: "amber" };

export function planName(code) {
  return PLAN_NAMES[code] || code || "—";
}

function asDate(value) {
  if (!value) return null;
  const date = new Date(`${value}${/[zZ]|[+-]\d\d:?\d\d$/.test(value) ? "" : "Z"}`);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function formatDate(value) {
  const date = asDate(value);
  return date ? date.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : "—";
}

export function formatDateTime(value) {
  const date = asDate(value);
  return date ? date.toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" }) : "—";
}

export function money(paise) {
  return `₹${((Number(paise) || 0) / 100).toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;
}
