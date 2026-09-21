import { useEffect, useState } from "react";
import { CreditCard } from "lucide-react";
import { api, getErrorMessage } from "../api/client";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";

interface RazorpayStatus {
  configured: boolean;
  test_mode: boolean;
  key_id: string;
}

interface RazorpayOrder {
  order_id: string;
  amount: number;
  currency: string;
  key_id: string;
}

interface PaymentSummary {
  status?: string;
  method?: string;
  amount?: number;
  currency?: string;
}

interface CheckoutInstance {
  open: () => void;
  on: (event: string, handler: (payload: { error?: { description?: string } }) => void) => void;
}

type RazorpayConstructor = new (options: Record<string, unknown>) => CheckoutInstance;

interface Result {
  ok: boolean;
  message?: string;
  orderId?: string;
  paymentId?: string;
  payment?: PaymentSummary | null;
}

const CHECKOUT_SRC = "https://checkout.razorpay.com/v1/checkout.js";

// The existing billing panel declares window.Razorpay with a narrower type, so
// read it through a local cast instead of re-declaring the global.
function razorpayConstructor(): RazorpayConstructor | undefined {
  return (window as unknown as { Razorpay?: RazorpayConstructor }).Razorpay;
}

function loadCheckout(): Promise<boolean> {
  if (razorpayConstructor()) return Promise.resolve(true);
  return new Promise((resolve) => {
    const script = document.createElement("script");
    script.src = CHECKOUT_SRC;
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.body.appendChild(script);
  });
}

export default function RazorpayTest() {
  const [status, setStatus] = useState<RazorpayStatus | null>(null);
  const [amountRupees, setAmountRupees] = useState("1");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<Result | null>(null);

  useEffect(() => {
    api
      .get<RazorpayStatus>("/razorpay-test/config")
      .then(({ data }) => setStatus(data))
      .catch((err) => setError(getErrorMessage(err)));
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
      const Razorpay = razorpayConstructor();
      if (!Razorpay) throw new Error("Could not load Razorpay Checkout");
      const { data: order } = await api.post<RazorpayOrder>("/razorpay-test/order", { amount_paise: paise });
      const checkout = new Razorpay({
        key: order.key_id,
        order_id: order.order_id,
        amount: order.amount,
        currency: order.currency,
        name: "DigiDARA Voice AI",
        description: "Razorpay test payment",
        theme: { color: "#0057c2" },
        handler: async (response: Record<string, string>) => {
          try {
            const { data } = await api.post<{ verified: boolean; payment: PaymentSummary | null }>(
              "/razorpay-test/verify",
              response,
            );
            setResult({ ok: true, orderId: order.order_id, paymentId: response.razorpay_payment_id, payment: data.payment });
          } catch (err) {
            setResult({ ok: false, message: getErrorMessage(err) });
          } finally {
            setBusy(false);
          }
        },
        modal: {
          ondismiss: () => {
            setBusy(false);
            setError("Checkout closed before payment");
          },
        },
      });
      checkout.on("payment.failed", (event) => {
        setResult({ ok: false, message: event?.error?.description || "Payment failed" });
        setBusy(false);
      });
      checkout.open();
    } catch (err) {
      setResult({ ok: false, message: getErrorMessage(err) });
      setBusy(false);
    }
  }

  const ready = status?.configured && status?.test_mode;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Razorpay test</h1>
        <p className="text-sm text-slate-500">
          Test-mode payment flow: create order, Razorpay Checkout, signature verification.
        </p>
      </div>
      {error && (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-semibold text-red-700">
          {error}
        </div>
      )}
      <Card className="space-y-4 p-5">
        {!status && !error && <p className="text-sm text-slate-500">Checking Razorpay configuration...</p>}
        {status && !status.configured && (
          <p className="text-sm">
            Razorpay keys are not configured on the server. Set RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET (test keys) in the
            Voice AI backend .env.
          </p>
        )}
        {status && status.configured && !status.test_mode && (
          <p className="text-sm">The configured key is not a test key. This page only works with rzp_test_ keys.</p>
        )}
        {ready && (
          <>
            <p className="text-sm">
              Test key <strong>{status.key_id}</strong>. Use card 4111 1111 1111 1111 with any future expiry and any CVV, or
              UPI <code>success@razorpay</code>. No real money moves.
            </p>
            <label className="block max-w-xs text-sm font-semibold" htmlFor="rzp-amount">
              Amount (Rs, 1 to 500)
              <input
                id="rzp-amount"
                type="number"
                min={1}
                max={500}
                step={1}
                value={amountRupees}
                onChange={(e) => setAmountRupees(e.target.value)}
                disabled={busy}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2"
              />
            </label>
            <Button onClick={pay} disabled={busy}>
              <CreditCard size={16} className="mr-2 inline" />
              {busy ? "Waiting for payment..." : "Pay with Razorpay (test)"}
            </Button>
          </>
        )}
      </Card>
      {result && (
        <Card className="space-y-1 p-5 text-sm">
          <h2 className="text-base font-bold">{result.ok ? "Payment verified" : "Not completed"}</h2>
          {result.ok ? (
            <>
              <p>Order {result.orderId}</p>
              <p>Payment {result.paymentId}</p>
              {result.payment && (
                <p>
                  Status: {result.payment.status} - {result.payment.method} - {((result.payment.amount || 0) / 100).toFixed(2)}{" "}
                  {result.payment.currency}
                </p>
              )}
            </>
          ) : (
            <p>{result.message}</p>
          )}
        </Card>
      )}
    </div>
  );
}
