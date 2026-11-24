// Razorpay Checkout for autopay subscriptions. The script is loaded once and
// only the public key ID ever reaches the browser; amounts and plan IDs are
// decided by the server.
const CHECKOUT_SRC = "https://checkout.razorpay.com/v1/checkout.js";
const THEME_COLOR = "#352286";

let loader = null;

export function loadRazorpayCheckout() {
  if (typeof window !== "undefined" && window.Razorpay) return Promise.resolve(window.Razorpay);
  if (loader) return loader;
  loader = new Promise((resolve, reject) => {
    const existing = document.querySelector(`script[src="${CHECKOUT_SRC}"]`);
    const script = existing || document.createElement("script");
    const done = () => (window.Razorpay ? resolve(window.Razorpay) : fail());
    const fail = () => {
      loader = null;
      reject(new Error("Razorpay Checkout could not be loaded. Check your connection and try again."));
    };
    script.addEventListener("load", done, { once: true });
    script.addEventListener("error", fail, { once: true });
    if (!existing) {
      script.src = CHECKOUT_SRC;
      script.async = true;
      document.body.appendChild(script);
    }
  });
  return loader;
}

// Resolves with Razorpay's handler response ({razorpay_payment_id,
// razorpay_subscription_id, razorpay_signature}); rejects with
// {dismissed: true} when the customer closes Checkout.
// A failed attempt inside Checkout only calls onFailed: Razorpay keeps the
// window open so the customer can retry, and a later success still resolves.
export async function openSubscriptionCheckout({ keyId, subscriptionId, planName, prefill, onFailed }) {
  const Razorpay = await loadRazorpayCheckout();
  return new Promise((resolve, reject) => {
    const checkout = new Razorpay({
      key: keyId,
      subscription_id: subscriptionId,
      name: "BizDARA AI CRM",
      description: `${planName} plan – monthly autopay`,
      prefill: prefill || {},
      theme: { color: THEME_COLOR },
      handler: (response) => resolve(response),
      modal: { ondismiss: () => reject({ dismissed: true }) },
    });
    checkout.on?.("payment.failed", (response) => {
      onFailed?.(response?.error?.description || "Payment failed. You can retry in the Razorpay window.");
    });
    checkout.open();
  });
}
