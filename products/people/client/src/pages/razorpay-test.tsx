import { useEffect, useState } from "react";
import { CreditCard } from "lucide-react";
import { Layout } from "@/components/layout";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

declare global {
  interface Window { Razorpay?: new (options: Record<string, unknown>) => { open: () => void; on: (event: string, handler: (payload: any) => void) => void }; }
}

const CHECKOUT_SRC = "https://checkout.razorpay.com/v1/checkout.js";

function loadCheckout(): Promise<boolean> {
  if (window.Razorpay) return Promise.resolve(true);
  return new Promise((resolve) => {
    const script = document.createElement("script");
    script.src = CHECKOUT_SRC;
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.body.appendChild(script);
  });
}

async function call(path: string, body?: unknown) {
  const response = await fetchWithAuth(`/api/razorpay-test${path}`, body === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const payload = await response.json().catch(() => ({} as any));
  if (!response.ok || payload.success === false) throw new Error(payload.message || payload.error || "Request failed");
  return payload.data;
}

export default function RazorpayTest() {
  const [config, setConfig] = useState<{ configured: boolean; test_mode: boolean; key_id: string } | null>(null);
  const [error, setError] = useState("");
  const [amountRupees, setAmountRupees] = useState("1");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ ok: boolean; message?: string; orderId?: string; paymentId?: string; payment?: any } | null>(null);

  useEffect(() => {
    call("/config").then(setConfig).catch((err) => setError(err.message));
  }, []);

  const pay = async () => {
    const paise = Math.round(Number(amountRupees) * 100);
    if (!Number.isFinite(paise) || paise < 100 || paise > 50000) {
      setError("Enter an amount between Rs 1 and Rs 500");
      return;
    }
    setError("");
    setResult(null);
    setBusy(true);
    try {
      if (!(await loadCheckout()) || !window.Razorpay) throw new Error("Could not load Razorpay Checkout");
      const order = await call("/order", { amount_paise: paise });
      const checkout = new window.Razorpay({
        key: order.key_id,
        order_id: order.order_id,
        amount: order.amount,
        currency: order.currency,
        name: "DigiDARA People",
        description: "Razorpay test payment",
        theme: { color: "#2563eb" },
        handler: async (response: Record<string, string>) => {
          try {
            const data = await call("/verify", response);
            setResult({ ok: true, orderId: order.order_id, paymentId: response.razorpay_payment_id, payment: data.payment });
          } catch (err: any) {
            setResult({ ok: false, message: err.message });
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
    } catch (err: any) {
      setResult({ ok: false, message: err.message || "Could not start payment" });
      setBusy(false);
    }
  };

  const ready = config?.configured && config?.test_mode;

  return (
    <Layout>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold">Razorpay test</h1>
          <p className="text-muted-foreground">Test-mode payment flow: create order, Razorpay Checkout, signature verification.</p>
        </div>
        {error && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-semibold text-red-700">{error}</div>}
        <Card>
          <CardHeader><CardTitle>Test payment</CardTitle></CardHeader>
          <CardContent className="space-y-4">
            {!config && !error && <p className="text-sm text-muted-foreground">Checking Razorpay configuration...</p>}
            {config && !config.configured && <p className="text-sm">Razorpay keys are not configured on the server. Set RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET (test keys) in the People backend environment.</p>}
            {config && config.configured && !config.test_mode && <p className="text-sm">The configured key is not a test key. This page only works with rzp_test_ keys.</p>}
            {ready && (
              <>
                <p className="text-sm">Test key <strong>{config.key_id}</strong>. Use card 4111 1111 1111 1111 with any future expiry and any CVV, or UPI <code>success@razorpay</code>. No real money moves.</p>
                <div className="flex max-w-xs items-end gap-2">
                  <div className="flex-1">
                    <label className="text-sm font-medium" htmlFor="rzp-amount">Amount (Rs, 1 to 500)</label>
                    <Input id="rzp-amount" type="number" min={1} max={500} step={1} value={amountRupees} onChange={(e) => setAmountRupees(e.target.value)} disabled={busy} />
                  </div>
                  <Button onClick={pay} disabled={busy}><CreditCard className="mr-2 h-4 w-4" />{busy ? "Waiting..." : "Pay (test)"}</Button>
                </div>
              </>
            )}
          </CardContent>
        </Card>
        {result && (
          <Card>
            <CardHeader><CardTitle>{result.ok ? "Payment verified" : "Not completed"}</CardTitle></CardHeader>
            <CardContent className="space-y-1 text-sm">
              {result.ok ? (
                <>
                  <p>Order {result.orderId}</p>
                  <p>Payment {result.paymentId}</p>
                  {result.payment && <p>Status: {result.payment.status} - {result.payment.method} - {(result.payment.amount / 100).toFixed(2)} {result.payment.currency}</p>}
                </>
              ) : <p>{result.message}</p>}
            </CardContent>
          </Card>
        )}
      </div>
    </Layout>
  );
}
