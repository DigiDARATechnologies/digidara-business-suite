import { useEffect, useState } from "react";
import { IconCreditCard } from "@tabler/icons-react";
import api from "../api/client";
import Button from "../components/UI/Button.jsx";
import Card from "../components/UI/Card.jsx";
import Toast from "../components/UI/Toast.jsx";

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

const apiMessage = (err, fallback) => err?.response?.data?.message || fallback;

export default function RazorpayTest() {
  const [config, setConfig] = useState(null);
  const [amountRupees, setAmountRupees] = useState("1");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [toast, setToast] = useState("");

  useEffect(() => {
    api.get("/razorpay-test/config")
      .then(({ data }) => setConfig(data))
      .catch((err) => setToast(apiMessage(err, "Could not load Razorpay status")));
  }, []);

  async function pay() {
    const paise = Math.round(Number(amountRupees) * 100);
    if (!Number.isFinite(paise) || paise < 100 || paise > 50000) {
      setToast("Enter an amount between Rs 1 and Rs 500");
      return;
    }
    setBusy(true);
    setResult(null);
    try {
      if (!(await loadCheckout())) throw new Error("Could not load Razorpay Checkout");
      const { data: order } = await api.post("/razorpay-test/order", { amount_paise: paise });
      const checkout = new window.Razorpay({
        key: order.key_id,
        order_id: order.order_id,
        amount: order.amount,
        currency: order.currency,
        name: "Digidara CRM",
        description: "Razorpay test payment",
        theme: { color: "#2563eb" },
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
        modal: { ondismiss: () => { setBusy(false); setToast("Checkout closed before payment"); } },
      });
      checkout.on("payment.failed", (event) => {
        setResult({ ok: false, message: event?.error?.description || "Payment failed" });
        setBusy(false);
      });
      checkout.open();
    } catch (err) {
      setResult({ ok: false, message: apiMessage(err, err.message || "Could not start payment") });
      setBusy(false);
    }
  }

  const ready = config?.configured && config?.test_mode;

  return (
    <div className="page">
      <Toast toast={toast} />
      <Card>
        <h2>Razorpay test</h2>
        <p>Test-mode payment flow: create order, Razorpay Checkout, signature verification.</p>
        {!config && <p>Checking Razorpay configuration...</p>}
        {config && !config.configured && <p>Razorpay keys are not configured on the server. Set RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET (test keys) in the CRM backend .env.</p>}
        {config && config.configured && !config.test_mode && <p>The configured key is not a test key. This page only works with rzp_test_ keys.</p>}
        {ready && (
          <>
            <p>Test key <strong>{config.key_id}</strong>. Use card 4111 1111 1111 1111, any future expiry and any CVV, or UPI <code>success@razorpay</code>. No real money moves.</p>
            <label className="field"><span>Amount (Rs, 1 to 500)</span>
              <input type="number" min="1" max="500" step="1" value={amountRupees} onChange={(e) => setAmountRupees(e.target.value)} disabled={busy} />
            </label>
            <Button onClick={pay} disabled={busy}><IconCreditCard size={18} /> {busy ? "Waiting for payment..." : "Pay with Razorpay (test)"}</Button>
          </>
        )}
      </Card>
      {result && (
        <Card>
          {result.ok ? (
            <>
              <h3>Payment verified</h3>
              <p>Order {result.orderId}<br />Payment {result.paymentId}</p>
              {result.payment && <p>Status: {result.payment.status} - {result.payment.method} - {(result.payment.amount / 100).toFixed(2)} {result.payment.currency}</p>}
            </>
          ) : (
            <><h3>Not completed</h3><p>{result.message}</p></>
          )}
        </Card>
      )}
    </div>
  );
}
