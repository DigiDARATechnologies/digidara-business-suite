export type RazorpayStatus = { configured: boolean; test_mode: boolean; key_id: string };
export type RazorpayOrder = { order_id: string; amount: number; currency: string; key_id: string };
export type RazorpayPayment = { status?: string; method?: string; amount?: number; currency?: string } | null;

function apiUrl(path: string): string {
  const base = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  return `${base}/api/razorpay-test${path}`;
}

async function request<T>(path: string, token: string, body?: unknown): Promise<T> {
  const res = await fetch(apiUrl(path), {
    method: body === undefined ? "GET" : "POST",
    headers: { Authorization: `Bearer ${token}`, ...(body === undefined ? {} : { "Content-Type": "application/json" }) },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const payload = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof payload.detail === "string" ? payload.detail : "Request failed");
  return payload as T;
}

export const fetchRazorpayStatus = (token: string) => request<RazorpayStatus>("/config", token);
export const createRazorpayOrder = (token: string, amountPaise: number) =>
  request<RazorpayOrder>("/order", token, { amount_paise: amountPaise });
export const verifyRazorpayPayment = (token: string, response: Record<string, string>) =>
  request<{ verified: boolean; payment: RazorpayPayment }>("/verify", token, response);

const CHECKOUT_SRC = "https://checkout.razorpay.com/v1/checkout.js";

export type RazorpayCheckout = {
  open: () => void;
  on: (event: string, handler: (payload: { error?: { description?: string } }) => void) => void;
};

declare global {
  interface Window {
    Razorpay?: new (options: Record<string, unknown>) => RazorpayCheckout;
  }
}

export function loadCheckout(): Promise<boolean> {
  if (typeof window === "undefined") return Promise.resolve(false);
  if (window.Razorpay) return Promise.resolve(true);
  return new Promise((resolve) => {
    const script = document.createElement("script");
    script.src = CHECKOUT_SRC;
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.body.appendChild(script);
  });
}
