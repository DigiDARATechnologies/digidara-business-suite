"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

export const ADMIN_COOKIE = "admin_token";
const ADMIN_MAX_AGE_SECONDS = 60 * 60 * 2; // matches the backend's default admin token life

function apiUrl(path: string): string {
  return `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"}${path}`;
}

async function detail(res: Response): Promise<string> {
  try {
    const body = await res.json();
    if (typeof body.detail === "string") return body.detail;
  } catch {}
  return "Something went wrong. Please try again.";
}

/* ── session ─────────────────────────────────────────────────────── */

export type AdminSession = { access_token: string; email: string; role: string };

export async function verifyAdminOtp(challengeId: string, otp: string): Promise<AdminSession> {
  const res = await fetch(apiUrl("/api/admin/verify-otp"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ challenge_id: challengeId, otp }),
  });
  if (!res.ok) throw new Error(await detail(res));
  return res.json();
}

export function storeAdminSession(token: string) {
  const secure = typeof location !== "undefined" && location.protocol === "https:" ? "; secure" : "";
  document.cookie = `${ADMIN_COOKIE}=${token}; path=/; max-age=${ADMIN_MAX_AGE_SECONDS}; samesite=lax${secure}`;
}

export function clearAdminSession() {
  document.cookie = `${ADMIN_COOKIE}=; path=/; max-age=0`;
}

export function readAdminCookie(): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(new RegExp(`(?:^|; )${ADMIN_COOKIE}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : null;
}

/* ── API ─────────────────────────────────────────────────────────── */

export class AdminAuthError extends Error {}

async function adminGet<T>(path: string, token: string): Promise<T> {
  const res = await fetch(apiUrl(path), { headers: { Authorization: `Bearer ${token}` } });
  if (res.status === 401 || res.status === 403) throw new AdminAuthError(await detail(res));
  if (!res.ok) throw new Error(await detail(res));
  return res.json();
}

export type DayPoint = { date: string } & Record<string, number | string>;
export type CountItem = { key: string; count: number };
export type CustomerStatus = "active" | "inactive" | "new" | "out_of_credit";

export type AdminOverview = {
  days: number;
  customers: { total: number; new: number; new_prev: number; active_7d: number; paying: number; low_credit: number; out_of_credit: number };
  funnel: { key: string; label: string; count: number }[];
  users: number;
  agents: { total: number; set_up: number };
  conversations: { count: number; prev: number };
  messages: number;
  leads: { count: number; prev: number; hot: number; won: number };
  tokens: { used: number; prev: number };
  revenue_paise: { period: number; prev: number; total: number };
  series: DayPoint[];
  customers_by_plan: CountItem[];
  agents_by_channel: CountItem[];
  conversations_by_channel: CountItem[];
  leads_by_score: CountItem[];
  leads_by_stage: CountItem[];
  top_customers: { id: string; name: string; owner_email: string | null; tokens: number }[];
  recent_signups: { id: string; name: string; owner_email: string | null; plan: string; created_at: string }[];
};

export type AdminCustomer = {
  id: string; name: string; owner_email: string | null; plan: string; token_balance: number; agents: number;
  conversations: number; leads: number; tokens_used: number; revenue_paise: number; channels: string[];
  last_active: string | null; created_at: string; status: CustomerStatus;
};

export type AdminCustomerDetail = {
  id: string; name: string; plan: string; token_balance: number; widget_key: string; created_at: string;
  last_active: string | null; status: CustomerStatus;
  users: { email: string; role: string }[];
  agents: { id: string; name: string; channel: string; tone: string; setup_completed: boolean; conversations: number; knowledge_sources: number }[];
  connections: { channel: string; label: string; connected_at: string | null }[];
  totals: { conversations: number; messages: number; leads: number; tokens_used: number; revenue_paise: number; handoffs: number };
  series: DayPoint[];
  leads_by_stage: CountItem[];
  leads_by_score: CountItem[];
  recent_leads: { id: string; name: string | null; email: string | null; phone: string | null; channel: string; stage: string; lead_score: string | null; created_at: string }[];
  transactions: { id: string; pack_id: string; tokens: number; amount_paise: number; status: string; created_at: string; paid_at: string | null }[];
};

export type AdminRevenue = {
  days: number; total_paise: number; period_paise: number; prev_paise: number; paid_count: number; pending_count: number;
  failed_count: number; avg_order_paise: number; paying_customers: number; tokens_sold: number;
  series: DayPoint[];
  by_pack: { key: string; count: number; amount_paise: number }[];
  transactions: {
    id: string; tenant_id: string; customer: string; pack: string; tokens: number; amount_paise: number; status: string;
    order_id: string; created_at: string; paid_at: string | null;
  }[];
};

export type AdminUsage = {
  days: number; model: string; tokens: number; tokens_prev: number; input_tokens: number; output_tokens: number;
  ai_calls: number; avg_tokens_per_call: number; tokens_in_circulation: number;
  series: DayPoint[];
  top_customers: { id: string; name: string; tokens: number; calls: number }[];
  by_channel: CountItem[];
};

export type AdminChannels = {
  summary: { channel: string; agents: number; connected: number; conversations_30d: number; leads_30d: number }[];
  connections: { channel: string; tenant_id: string; customer: string; label: string; connected_at: string | null }[];
};

export type AdminSystem = {
  uptime_seconds: number; model: string;
  services: { name: string; ok: boolean; detail: string }[];
  crm_outbox: Record<string, number>;
  crm_failing: { id: string; event_type: string; attempts: number; error: string; created_at: string }[];
  webhooks_24h: number | null; out_of_credit_customers: number; low_credit_customers: number;
};

export const fetchAdminOverview = (t: string, days: number) => adminGet<AdminOverview>(`/api/admin/overview?days=${days}`, t);
export const fetchAdminCustomers = (t: string) => adminGet<AdminCustomer[]>("/api/admin/customers", t);
export const fetchAdminCustomer = (t: string, id: string) => adminGet<AdminCustomerDetail>(`/api/admin/customers/${id}`, t);
export const fetchAdminRevenue = (t: string, days: number) => adminGet<AdminRevenue>(`/api/admin/revenue?days=${days}`, t);
export const fetchAdminUsage = (t: string, days: number) => adminGet<AdminUsage>(`/api/admin/usage?days=${days}`, t);
export const fetchAdminChannels = (t: string) => adminGet<AdminChannels>("/api/admin/channels", t);
export const fetchAdminSystem = (t: string) => adminGet<AdminSystem>("/api/admin/system", t);

/** Loads admin data with the session cookie; an expired/invalid session sends the admin back to /login. */
export function useAdminData<T>(fetcher: (token: string) => Promise<T>, deps: unknown[] = []) {
  const router = useRouter();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    const token = readAdminCookie();
    if (!token) { router.push("/login"); return; }
    let cancelled = false;
    setLoading(true);
    fetcher(token)
      .then((d) => { if (!cancelled) { setData(d); setError(null); } })
      .catch((err) => {
        if (cancelled) return;
        if (err instanceof AdminAuthError) { clearAdminSession(); router.push("/login"); return; }
        setError(err instanceof Error ? err.message : "Failed to load");
      })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [router, tick, ...deps]);

  const reload = useCallback(() => setTick((n) => n + 1), []);
  return { data, error, loading, reload };
}

/* ── formatting ──────────────────────────────────────────────────── */

export const inr = (paise: number) =>
  "₹" + (paise / 100).toLocaleString("en-IN", { maximumFractionDigits: 0 });

export function timeAgo(iso: string | null): string {
  if (!iso) return "never";
  const mins = Math.max(0, Math.round((Date.now() - new Date(iso + "Z").getTime()) / 60000));
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  if (mins < 1440) return `${Math.round(mins / 60)}h ago`;
  if (mins < 43200) return `${Math.round(mins / 1440)}d ago`;
  return new Date(iso + "Z").toLocaleDateString();
}

export const fmtDate = (iso: string | null) => (iso ? new Date(iso + "Z").toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "—");

export const CHANNEL_LABEL: Record<string, string> = {
  website: "Website", whatsapp: "WhatsApp", messenger: "Messenger", instagram: "Instagram", test: "Dashboard test",
};
