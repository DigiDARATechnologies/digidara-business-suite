import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";

export interface PlatformTenant {
  id: number;
  name: string;
  slug: string;
  status: string;
  subscription_status: string;
  plan_code: string;
  effective_limits: string;
  trial_or_period_end: string | null;
  period_over: boolean;
  minute_limit: number | null;
  minutes_this_month: number;
  topup_minutes: number;
  calls_this_month: number;
  last_call_at: string | null;
  est_cost_inr_this_month: number;
  users: number;
  campaigns: number;
  customers: number;
  number_slots: number;
  numbers_held: number;
  owner_emails: string;
  last_login_at: string | null;
  created_at: string;
}

export interface PlatformSummary {
  tenants: number;
  active_paid: number;
  trials_running: number;
  pending_approval: number;
  calls_this_month: number;
  minutes_this_month: number;
  est_cost_inr_this_month: number;
}

type Row = Record<string, string | number | boolean | null>;

export interface PlatformTenantDetail {
  tenant: Row;
  users: Row[];
  campaigns: Row[];
  customers: number;
  usage_by_month: Row[];
  recent_calls: Row[];
  subscriptions: Row[];
  minute_topups: Row[];
  number_slots: Row[];
  numbers: string[];
  minutes: PlatformMinuteBalance;
  usage_by_day: PlatformDayUsage[];
  call_tokens: PlatformCallTokens[];
  gemini_live: { available: boolean; enabled: boolean; shared: boolean; last_four: string | null };
}

export interface PlatformCallTokens {
  id: number;
  created_at: string;
  language: string | null;
  minutes: number;
  caller_turns: number;
  instruction_tokens: number;
  text_in_tokens: number;
  cached_pct: number;
  tokens_per_turn: number | null;
  total_tokens: number;
  openai_inr: number;
}

export interface BulkDeleteResult {
  deleted: number;
  refused: number;
  results: { id: number; name?: string; deleted: boolean; reason: string }[];
}

/** Delete several workspaces; each gets the same safety checks as a single delete. */
export function useBulkDeleteWorkspaces() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: { tenantIds: number[]; confirm: string }) =>
      (await api.post<BulkDeleteResult>("/platform/tenants/bulk-delete", { tenant_ids: input.tenantIds, confirm: input.confirm })).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["platform"] }),
  });
}

export interface PlatformMinuteBalance {
  period_start: string;
  plan_limit: number | null;
  topup: number;
  allowance: number | null;
  used: number;
  remaining: number | null;
  unlimited: boolean;
}

export interface PlatformDayUsage {
  day: string;
  calls: number;
  minutes: number;
  tamil_calls: number;
  english_calls: number;
  tokens: number;
  openai_inr: number;
  telephony_inr: number;
  voice_inr: number;
  other_ai_inr: number;
  total_inr: number;
}

export interface PlatformUser {
  id: number;
  full_name: string;
  email: string;
  role_code: string;
  is_active: boolean;
  mfa_enabled: boolean;
  failed_login_attempts: number;
  is_locked: boolean;
  last_login_at: string | null;
  created_at: string | null;
  tenant_id: number | null;
  tenant_name: string | null;
  tenant_slug: string | null;
  tenant_status: string | null;
  subscription_status: string | null;
}

export interface PlatformUsersResult {
  summary: { users: number; active: number; admins: number; agents: number; logged_in_30_days: number; locked: number };
  users: PlatformUser[];
}

export type PaymentType = "payment_page" | "minute_topup" | "plan_subscription" | "number_slot" | "manual_credit";

/** A real charge (from Razorpay's signed webhooks) or an admin minute credit. */
export interface PlatformPayment {
  key: string;
  date: string | null;
  type: PaymentType;
  detail: string | null;
  tenant_id: number | null;
  tenant_name: string | null;
  amount_paise: number;
  refunded_paise: number;
  status: string | null;
  reference: string | null;
  subscription_id: string | null;
  email: string | null;
  phone: string | null;
  method: string | null;
  counts_as_received: boolean;
}

/** A plan subscription or number slot record, at its current list price. */
export interface PlatformRecurring {
  key: string;
  date: string | null;
  type: "plan_subscription" | "number_slot";
  detail: string | null;
  tenant_id: number | null;
  tenant_name: string | null;
  list_price_paise: number;
  status: string | null;
  reference: string | null;
  valid_until: string | null;
}

export interface PaymentSummary {
  received_this_month_paise: number;
  received_all_time_paise: number;
  refunded_paise: number;
  payments_received: number;
  failed_payments: number;
  unmatched_payments: number;
  active_subscriptions: number;
  active_number_slots: number;
  monthly_recurring_paise: number;
}

export interface PlatformPaymentsResult {
  summary: PaymentSummary;
  payments: PlatformPayment[];
  recurring: PlatformRecurring[];
}

export interface PlatformMonth {
  month: string;
  revenue_inr: number;
  new_workspaces: number;
  calls: number;
  minutes: number;
  ai_cost_inr: number;
}

export interface PlatformDashboard {
  workspaces: { total: number; paid: number; trials_running: number; trials_ended: number; pending_approval: number; new_this_month: number };
  users: { total: number; active: number; signed_in_30_days: number };
  this_month: { calls: number; minutes: number; ai_cost_inr: number };
  payments: PaymentSummary;
  monthly: PlatformMonth[];
  recent_payments: PlatformPayment[];
  pending_workspaces: { id: number; name: string; slug: string; created_at: string | null }[];
  newest_workspaces: { id: number; name: string; slug: string; subscription_status: string; created_at: string | null }[];
}

export function usePlatformDashboard() {
  return useQuery({
    queryKey: ["platform", "dashboard"],
    queryFn: async () => (await api.get<PlatformDashboard>("/platform/dashboard")).data,
  });
}

export function usePlatformUsers() {
  return useQuery({
    queryKey: ["platform", "users"],
    queryFn: async () => (await api.get<PlatformUsersResult>("/platform/users")).data,
  });
}

export function usePlatformPayments() {
  return useQuery({
    queryKey: ["platform", "payments"],
    queryFn: async () => (await api.get<PlatformPaymentsResult>("/platform/payments")).data,
  });
}

export function usePlatformAccess() {
  return useQuery({
    queryKey: ["platform", "access"],
    queryFn: async () => (await api.get<{ allowed: boolean; platform_only?: boolean }>("/platform/access")).data,
    retry: false,
    staleTime: 5 * 60_000,
  });
}

export function usePlatformTenants() {
  return useQuery({
    queryKey: ["platform", "tenants"],
    queryFn: async () => (await api.get<{ summary: PlatformSummary; tenants: PlatformTenant[] }>("/platform/tenants")).data,
  });
}

export function usePlatformTenant(id: number) {
  return useQuery({
    queryKey: ["platform", "tenant", id],
    queryFn: async () => (await api.get<PlatformTenantDetail>(`/platform/tenants/${id}`)).data,
    enabled: Number.isFinite(id),
  });
}

type ActionArgs =
  | { kind: "approve"; tenantId: number }
  | { kind: "minutes"; tenantId: number; minutes: number; note?: string }
  | { kind: "grantSlot"; tenantId: number; months: number }
  | { kind: "renewSlot"; tenantId: number; slotId: number; months: number }
  | { kind: "endSlot"; tenantId: number; slotId: number }
  | { kind: "delete"; tenantId: number; confirmSlug: string }
  | { kind: "geminiOn"; tenantId: number; apiKey: string }
  | { kind: "geminiOff"; tenantId: number };

export function usePlatformAction() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (a: ActionArgs) => {
      const base = `/platform/tenants/${a.tenantId}`;
      const call = (path: string, body?: unknown) => api.post<{ message: string }>(base + path, body ?? {});
      switch (a.kind) {
        case "approve": return (await call("/approve")).data;
        case "minutes": return (await call("/minutes", { minutes: a.minutes, note: a.note ?? "" })).data;
        case "grantSlot": return (await call("/number-slots", { months: a.months })).data;
        case "renewSlot": return (await call(`/number-slots/${a.slotId}/renew`, { months: a.months })).data;
        case "endSlot": return (await call(`/number-slots/${a.slotId}/end`)).data;
        case "delete": return (await call("/delete", { confirm_slug: a.confirmSlug })).data;
        case "geminiOn": return (await call("/gemini-live", { api_key: a.apiKey })).data;
        case "geminiOff": return (await api.delete<{ message: string }>(`${base}/gemini-live`)).data;
      }
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["platform"] }),
  });
}

export interface PlatformUsageRow {
  id: number;
  name: string;
  slug: string;
  is_own: boolean;
  calls: number;
  minutes: number;
  input_audio_tokens: number;
  output_audio_tokens: number;
  input_text_tokens: number;
  output_text_tokens: number;
  transcription_tokens: number;
  cached_tokens: number;
  total_tokens: number;
  openai_usd: number;
  voice_usd: number;
  voice_characters: number;
  telephony_usd: number;
  other_ai_usd: number;
  other_ai_requests: number;
  total_usd: number;
  total_inr: number;
  inr_per_minute: number | null;
}

export interface PlatformUsageResult {
  from: string;
  to: string;
  usd_to_inr: number;
  totals: Omit<PlatformUsageRow, "id" | "name" | "slug" | "is_own" | "inr_per_minute"> & { own_total_inr: number };
  tenants: PlatformUsageRow[];
}

/** Tokens and estimated provider cost per workspace for a date range (inclusive). */
export function usePlatformUsage(from: string, to: string) {
  return useQuery({
    queryKey: ["platform", "usage", from, to],
    queryFn: async () =>
      (await api.get<PlatformUsageResult>("/platform/usage", { params: { start: from || undefined, end: to || undefined } })).data,
  });
}
