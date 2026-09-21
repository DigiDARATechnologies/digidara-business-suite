import React, { useEffect, useState } from "react";
import { FiCreditCard } from "react-icons/fi";
import api from "../../../services/api";
import PageHeader from "../../../components/ui/PageHeader";
import ActionButton from "../../../components/ui/ActionButton";

const CHECKOUT_SRC = "https://checkout.razorpay.com/v1/checkout.js";

function loadCheckout() {
  if (window.Razorpay) return Promise.resolve(true);
  return new Promise((resolve) => {
    const script = document.createElement("script");
    script.src = CHECKOUT_SRC;
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.body.appendChild(script);
  });
}

const apiMessage = (err, fallback) => err?.response?.data?.message || err?.message || fallback;

export default function RazorpayTest() {
  const [config, setConfig] = useState(null);
  const [amountRupees, setAmountRupees] = useState("1");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  useEffect(() => {
    api.get("/razorpay-test/config")
      .then(({ data }) => setConfig(data))
      .catch((err) => setError(apiMessage(err, "Could not load Razorpay status")));
  }, []);

  async function pay() {
    const paise = Math.round(Number(amountRupees) * 100);
    if (!Number.isFinite(paise) || paise < 100 || paise > 50000) {
      setError("Enter an amount between Rs 1 and Rs 500");
      return;
    }
    setError("");
    setResult(null);
    setBusy(true);
    try {
      if (!(await loadCheckout())) throw new Error("Could not load Razorpay Checkout");
      const { data: order } = await api.post("/razorpay-test/order", { amount_paise: paise });
      const checkout = new window.Razorpay({
        key: order.key_id,
        order_id: order.order_id,
        amount: order.amount,
        currency: order.currency,
        name: "DigiDARA Finance",
        description: "Razorpay test payment",
        theme: { color: "#6D4AFF" },
        handler: async (response) => {
          try {
            const { data } = await api.post("/razorpay-test/verify", response);
            setResult({ ok: true, orderId: order.order_id, paymentId: response.razorpay_payment_id, payment: data.payment });
          } catch (err) {
            setResult({ ok: false, message: apiMessage(err, "Signature verification failed") });
          } finally {
            setBusy(false);
          }
        },
        modal: { ondismiss: () => { setBusy(false); setError("Checkout closed before payment"); } },
      });
      checkout.on("payment.failed", (event) => {
        setResult({ ok: false, message: event?.error?.description || "Payment failed" });
        setBusy(false);
      });
      checkout.open();
    } catch (err) {
      setResult({ ok: false, message: apiMessage(err, "Could not start payment") });
      setBusy(false);
    }
  }

  const ready = config?.configured && config?.test_mode;

  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Payments" title="Razorpay test" description="Test-mode payment flow: create order, Razorpay Checkout, signature verification." />
      {error && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-semibold text-red-700">{error}</div>}
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        {!config && !error && <p className="text-sm text-slate-500">Checking Razorpay configuration...</p>}
        {config && !config.configured && <p className="text-sm">Razorpay keys are not configured on the server. Set RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET (test keys) in the Finance backend environment.</p>}
        {config && config.configured && !config.test_mode && <p className="text-sm">The configured key is not a test key. This page only works with rzp_test_ keys.</p>}
        {ready && (
          <div className="space-y-4">
            <p className="text-sm">Test key <strong>{config.key_id}</strong>. Use card 4111 1111 1111 1111 with any future expiry and any CVV, or UPI <code>success@razorpay</code>. No real money moves.</p>
            <label className="block max-w-xs text-sm font-semibold" htmlFor="rzp-amount">Amount (Rs, 1 to 500)
              <input id="rzp-amount" type="number" min="1" max="500" step="1" value={amountRupees} onChange={(e) => setAmountRupees(e.target.value)} disabled={busy} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2" />
            </label>
            <ActionButton icon={FiCreditCard} onClick={pay} disabled={busy}>{busy ? "Waiting for payment..." : "Pay with Razorpay (test)"}</ActionButton>
          </div>
        )}
      </section>
      {result && (
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm text-sm">
          <h2 className="mb-2 text-base font-bold">{result.ok ? "Payment verified" : "Not completed"}</h2>
          {result.ok ? (
            <>
              <p>Order {result.orderId}</p>
              <p>Payment {result.paymentId}</p>
              {result.payment && <p>Status: {result.payment.status} - {result.payment.method} - {(result.payment.amount / 100).toFixed(2)} {result.payment.currency}</p>}
            </>
          ) : <p>{result.message}</p>}
        </section>
      )}
    </div>
  );
}
