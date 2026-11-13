import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";

export interface Plan {
  code: string;
  name: string;
  price_inr_paise: number;
  monthly_call_limit: number;
  monthly_minute_limit: number | null;
  overage_paise_per_min: number | null;
  seat_limit: number;
  campaign_limit: number | null;
  phone_number_limit: number | null;
  phone_number_price_paise?: number | null;
  checkout_enabled?: boolean;
  /** Sold through a Razorpay Payment Page (one paid month per payment). */
  payment_page?: boolean;
}

export interface Usage {
  plan_code: string;
  minutes_used: number;
  minute_limit: number | null;
  topup_minutes?: number;
  period_start: string;
}

export interface MinutePack {
  minutes: number;
  price_paise: number;
  rate_paise: number;
}

interface MinutePacks {
  packs: MinutePack[];
  checkout_enabled: boolean;
}

interface MinutePackCheckout {
  razorpay_order_id: string;
  razorpay_key_id: string;
  amount_paise: number;
  minutes: number;
}

/** Minutes left this month (plan + paid packs); null when the workspace has no minute cap. */
export function minutesLeft(usage: Usage | undefined): number | null {
  if (!usage || !usage.minute_limit) return null;
  return Math.max(0, usage.minute_limit + (usage.topup_minutes ?? 0) - usage.minutes_used);
}

export function useMinutePacks() {
  return useQuery({
    queryKey: ["billing", "minute-packs"],
    queryFn: async () => (await api.get<MinutePacks>("/billing/minute-packs")).data,
  });
}

export function useBuyMinutePack() {
  return useMutation({
    mutationFn: async (minutes: number) =>
      (await api.post<MinutePackCheckout>("/billing/minute-packs/checkout", { minutes })).data,
  });
}

export interface Subscription {
  plan_code: string;
  subscription_status: string;
  current_period_end: string | null;
  cancel_at_period_end: boolean;
  paid_by_payment_page?: boolean;
}

interface CheckoutResult {
  razorpay_subscription_id: string;
  razorpay_key_id: string;
  plan_code: string;
}

const PLANS_KEY = ["billing", "plans"] as const;
const SUBSCRIPTION_KEY = ["billing", "subscription"] as const;

export function useUsage() {
  return useQuery({
    queryKey: ["billing", "usage"],
    queryFn: async () => (await api.get<Usage>("/billing/usage")).data,
    // Admin-only endpoint: agents simply get no usage data (no retries, no noise).
    retry: false,
  });
}

export function usePlans() {
  return useQuery({
    queryKey: PLANS_KEY,
    queryFn: async () => (await api.get<Plan[]>("/billing/plans")).data,
  });
}

export function useSubscription() {
  return useQuery({
    queryKey: SUBSCRIPTION_KEY,
    queryFn: async () => (await api.get<Subscription>("/billing/subscription")).data,
  });
}

export function useCheckout() {
  return useMutation({
    mutationFn: async (planCode: string) =>
      (await api.post<CheckoutResult>("/billing/checkout", { plan_code: planCode })).data,
  });
}

export function useCancelSubscription() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => (await api.post<Subscription>("/billing/cancel")).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: SUBSCRIPTION_KEY }),
  });
}

export interface NumberSlot {
  id: number;
  source: "razorpay" | "manual" | "legacy";
  status: string;
  paid_until: string | null;
  cancel_at_period_end: boolean;
  auto_renewal_pending?: boolean;
}

export interface NumberSlots {
  price_paise: number;
  live_slots: number;
  numbers_used: number;
  slots: NumberSlot[];
  checkout_enabled: boolean;
  payment_page?: boolean;
}

const NUMBERS_KEY = ["billing", "numbers"] as const;

export function useNumberSlots() {
  return useQuery({
    queryKey: NUMBERS_KEY,
    queryFn: async () => (await api.get<NumberSlots>("/billing/numbers")).data,
    retry: false,
  });
}

export function useBuyNumberSlot() {
  return useMutation({
    mutationFn: async () =>
      (await api.post<{ razorpay_subscription_id: string; razorpay_key_id: string }>("/billing/numbers/checkout")).data,
  });
}

export function useCancelNumberSlot() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (slotId: number) => (await api.post<{ message: string }>(`/billing/numbers/${slotId}/cancel`)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: NUMBERS_KEY }),
  });
}

/** Records which workspace is paying, then returns the Razorpay Payment Page URL. */
export function usePaymentPage() {
  return useMutation({
    mutationFn: async (product: string) => (await api.post<{ url: string }>("/billing/payment-page", { product })).data,
  });
}


export interface AutoRenewalStatus {
  available: boolean;
  subscription: { plan_code: string; status: string; next_charge_at: string | null; cancel_at_period_end: boolean } | null;
}
export function useAutoRenewal() {
  return useQuery({queryKey:["billing","auto-renewal"],queryFn:async () => (await api.get<AutoRenewalStatus>("/billing/auto-renewal")).data});
}
export function useStartAutoRenewal() {
  return useMutation({mutationFn:async (body:{product:string;slot_id?:number}) =>
    (await api.post<{razorpay_subscription_id:string;razorpay_key_id:string;first_charge_at:string|null;amount_paise:number}>("/billing/auto-renewal",body)).data});
}
export function useStopAutoRenewal() {
  return useMutation({mutationFn:async (slotId?:number) =>
    (await api.post<{message:string}>("/billing/auto-renewal/cancel",{slot_id:slotId})).data});
}


export function useResumeAutoRenewal() {
  return useMutation({mutationFn:async (slotId?:number) =>
    (await api.post<{url:string}>("/billing/auto-renewal/resume",{slot_id:slotId})).data});
}

/** Optional GSTIN printed on Razorpay invoices (for GST input credit). */
export interface GstDetails { gstin: string; legal_name: string }
export function useGstDetails() {
  return useQuery({queryKey:["billing","gst-details"],queryFn:async () => (await api.get<GstDetails>("/billing/gst-details")).data});
}
export function useSaveGstDetails() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn:async (body:GstDetails) => (await api.put<GstDetails>("/billing/gst-details",body)).data,
    onSuccess:() => queryClient.invalidateQueries({queryKey:["billing","gst-details"]}),
  });
}
