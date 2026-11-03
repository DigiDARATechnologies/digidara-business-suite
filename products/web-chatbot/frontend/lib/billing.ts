export type Pack = {
  id: string;
  label: string;
  tokens: number;
  amount_paise: number;
  popular: boolean;
};

export type Plan = {
  code: string;
  label: string;
  amount_paise: number;
  tokens: number;
  social_channels: number;
  channel_limit: number;
  allowed_channels: string[];
  documents: number | null;
  popular: boolean;
};

export type BillingInfo = {
  /** Tokens left this month (plan tokens left + pack tokens); 0 when unlimited. */
  balance_tokens: number;
  unlimited: boolean;
  tokens_used: number;
  token_allowance: number | null;
  pack_tokens: number;
  trial_tokens: number;
  trial_days: number;
  trial_ends_at: string | null;
  channel_slots: number | null;
  channels_used: number;
  allowed_channels: string[];
  selected_channels: string[];
  extra_channel_price_paise: number;
  razorpay_configured: boolean;
  razorpay_key_id: string | null;
  packs: Pack[];
  plans: Plan[];
  plan: string;
  subscription_status: string;
  current_period_end: string | null;
};

export type Transaction = {
  id: string;
  pack_id: string;
  tokens: number;
  amount_paise: number;
  currency: string;
  status: "created" | "paid" | "failed";
  created_at: string;
  paid_at: string | null;
};

type Order = { order_id: string; amount_paise: number; currency: string; key_id: string; pack_id: string };

type RazorpayResponse = {
  razorpay_order_id: string;
  razorpay_payment_id: string;
  razorpay_signature: string;
};

declare global {
  interface Window {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    Razorpay?: any;
  }
}

function apiUrl(path: string): string {
  const base = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  return `${base}${path}`;
}

async function request<T>(token: string, path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(apiUrl(path), {
    ...init,
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}`, ...(init?.headers ?? {}) },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(typeof body.detail === "string" ? body.detail : "Request failed");
  }
  return res.json();
}

export const fetchBilling = (token: string) => request<BillingInfo>(token, "/api/billing");
export const fetchTransactions = (token: string) => request<Transaction[]>(token, "/api/billing/transactions");

export function formatInr(paise: number): string {
  return `₹${(paise / 100).toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;
}

export function formatCompact(n: number): string {
  if (Math.abs(n) >= 1_000_000) return `${(n / 1_000_000).toFixed(n % 1_000_000 === 0 ? 0 : 1)}M`;
  if (Math.abs(n) >= 1_000) return `${(n / 1_000).toFixed(n % 1_000 === 0 ? 0 : 1)}K`;
  return String(n);
}

function loadCheckoutScript(): Promise<void> {
  if (window.Razorpay) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = "https://checkout.razorpay.com/v1/checkout.js";
    s.onload = () => resolve();
    s.onerror = () => reject(new Error("Could not load the payment window. Check your connection."));
    document.body.appendChild(s);
  });
}

/** Opens Razorpay Checkout for a monthly plan. Resolves true once the
 *  payment window reports success (the plan activates via webhook). */
export async function subscribePlan(token: string, plan: Plan, email: string | undefined, channels?: string[]): Promise<boolean> {
  const sub = await request<{ subscription_id: string; key_id: string }>(token, "/api/billing/subscribe", {
    method: "POST",
    body: JSON.stringify({ plan_code: plan.code, channels }),
  });
  await loadCheckoutScript();
  return new Promise<boolean>((resolve, reject) => {
    const rzp = new window.Razorpay({
      key: sub.key_id,
      subscription_id: sub.subscription_id,
      name: "Digidara",
      description: `${plan.label} plan · ${formatCompact(plan.tokens)} AI tokens/month`,
      prefill: { email },
      theme: { color: "#6366f1" },
      handler: () => resolve(true),
      modal: { ondismiss: () => resolve(false) },
    });
    rzp.on("payment.failed", (r: { error?: { description?: string } }) =>
      reject(new Error(r.error?.description || "Payment failed")),
    );
    rzp.open();
  });
}

export const cancelPlan = (token: string) =>
  request<{ message: string }>(token, "/api/billing/cancel", { method: "POST" });

/** Opens Razorpay Checkout for a pack. Resolves true once the payment was
 *  verified and credited, false if the user closed the window. */
export async function buyPack(token: string, pack: Pack, email: string | undefined): Promise<boolean> {
  const order = await request<Order>(token, "/api/billing/orders", {
    method: "POST",
    body: JSON.stringify({ pack_id: pack.id }),
  });
  await loadCheckoutScript();

  return new Promise<boolean>((resolve, reject) => {
    const rzp = new window.Razorpay({
      key: order.key_id,
      order_id: order.order_id,
      amount: order.amount_paise,
      currency: order.currency,
      name: "Digidara",
      description: `${pack.label} · AI token pack`,
      prefill: { email },
      theme: { color: "#6366f1" },
      handler: (response: RazorpayResponse) => {
        request(token, "/api/billing/verify", { method: "POST", body: JSON.stringify(response) })
          .then(() => resolve(true))
          .catch(reject);
      },
      modal: { ondismiss: () => resolve(false) },
    });
    rzp.on("payment.failed", (r: { error?: { description?: string } }) =>
      reject(new Error(r.error?.description || "Payment failed")),
    );
    rzp.open();
  });
}


export type BillingWhatsAppPreferences = { phone: string | null; consent: boolean | number };
export function fetchBillingWhatsApp(token: string) { return request<BillingWhatsAppPreferences>(token,"/api/billing/whatsapp-notifications"); }
export function saveBillingWhatsApp(token: string, value: BillingWhatsAppPreferences) { return request<BillingWhatsAppPreferences>(token,"/api/billing/whatsapp-notifications",{method:"PUT",body:JSON.stringify(value)}); }

export const selectPlatforms = (token: string, channels: string[]) => request<{channels: string[]}>(token, "/api/billing/platforms", {method: "PUT", body: JSON.stringify({channels})});
