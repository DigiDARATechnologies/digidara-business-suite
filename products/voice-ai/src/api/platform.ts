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
}

export function usePlatformAccess() {
  return useQuery({
    queryKey: ["platform", "access"],
    queryFn: async () => (await api.get<{ allowed: boolean }>("/platform/access")).data,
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
  | { kind: "endSlot"; tenantId: number; slotId: number };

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
      }
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["platform"] }),
  });
}
