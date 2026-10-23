const SHORT_RAZORPAY_PAYMENT_PAGE_URL = "https://rzp.io/rzp/teY8VIb";
const DEFAULT_RAZORPAY_PAYMENT_PAGE_URL = "https://pages.razorpay.com/pl_Tq2aiDrojgGGkg/view";

const configuredPaymentPageUrl = (
  import.meta.env.VITE_RAZORPAY_PAYMENT_PAGE_URL || DEFAULT_RAZORPAY_PAYMENT_PAGE_URL
).trim();

export const RAZORPAY_PAYMENT_PAGE_URL = configuredPaymentPageUrl === SHORT_RAZORPAY_PAYMENT_PAGE_URL
  ? DEFAULT_RAZORPAY_PAYMENT_PAGE_URL
  : configuredPaymentPageUrl;

export function razorpayPaymentPageUrl(email) {
  const url = new URL(RAZORPAY_PAYMENT_PAGE_URL);
  if (email?.trim()) url.searchParams.set("email", email.trim());
  return url.toString();
}
