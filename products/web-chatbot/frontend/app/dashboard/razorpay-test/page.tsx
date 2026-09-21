"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { readSessionCookie } from "../../../lib/auth";
import {
  createRazorpayOrder,
  fetchRazorpayStatus,
  loadCheckout,
  RazorpayPayment,
  RazorpayStatus,
  verifyRazorpayPayment,
} from "../../../lib/razorpay";
import { Button, Card, FieldError, Input, Label, Logo } from "../../../components/ui";

type Result = { ok: boolean; message?: string; orderId?: string; paymentId?: string; payment?: RazorpayPayment };

export default function RazorpayTestPage() {
  const router = useRouter();
  const [token, setToken] = useState<string | null>(null);
  const [status, setStatus] = useState<RazorpayStatus | null>(null);
  const [amountRupees, setAmountRupees] = useState("1");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<Result | null>(null);

  useEffect(() => {
    const sessionToken = readSessionCookie();
    if (!sessionToken) {
      router.push("/login?redirect=/dashboard/razorpay-test");
      return;
    }
    setToken(sessionToken);
    fetchRazorpayStatus(sessionToken)
      .then(setStatus)
      .catch((err: Error) => setError(err.message));
  }, [router]);

  async function pay() {
    if (!token) return;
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
      const order = await createRazorpayOrder(token, paise);
      const checkout = new window.Razorpay({
        key: order.key_id,
        order_id: order.order_id,
        amount: order.amount,
        currency: order.currency,
        name: "DigiDARA Web Chatbot",
        description: "Razorpay test payment",
        theme: { color: "#4f46e5" },
        handler: async (response: Record<string, string>) => {
          try {
            const data = await verifyRazorpayPayment(token, response);
            setResult({ ok: true, orderId: order.order_id, paymentId: response.razorpay_payment_id, payment: data.payment });
          } catch (err) {
            setResult({ ok: false, message: (err as Error).message });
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
      setResult({ ok: false, message: (err as Error).message || "Could not start payment" });
      setBusy(false);
    }
  }

  const ready = status?.configured && status?.test_mode;

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200/80 bg-white/70">
        <div className="mx-auto flex max-w-3xl items-center justify-between px-6 py-4">
          <Logo />
          <Link href="/dashboard" className="text-sm text-indigo-600 hover:underline">
            Back to dashboard
          </Link>
        </div>
      </header>
      <main className="mx-auto flex max-w-3xl flex-col gap-6 px-6 py-8">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Razorpay test</h1>
          <p className="text-sm text-slate-500">Test-mode payment flow: create order, Razorpay Checkout, signature verification.</p>
        </div>
        {error && <FieldError>{error}</FieldError>}
        <Card>
          {!status && !error && <p className="text-sm text-slate-500">Checking Razorpay configuration...</p>}
          {status && !status.configured && (
            <p className="text-sm">
              Razorpay keys are not configured on the server. Set RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET (test keys) in the
              web-chatbot backend environment.
            </p>
          )}
          {status && status.configured && !status.test_mode && (
            <p className="text-sm">The configured key is not a test key. This page only works with rzp_test_ keys.</p>
          )}
          {ready && (
            <div className="flex flex-col gap-4">
              <p className="text-sm">
                Test key <strong>{status.key_id}</strong>. Use card 4111 1111 1111 1111 with any future expiry and any CVV, or UPI{" "}
                <code>success@razorpay</code>. No real money moves.
              </p>
              <div className="max-w-xs">
                <Label htmlFor="rzp-amount">Amount (Rs, 1 to 500)</Label>
                <Input
                  id="rzp-amount"
                  type="number"
                  min={1}
                  max={500}
                  step={1}
                  value={amountRupees}
                  onChange={(e) => setAmountRupees(e.target.value)}
                  disabled={busy}
                />
              </div>
              <div>
                <Button onClick={pay} disabled={busy}>
                  {busy ? "Waiting for payment..." : "Pay with Razorpay (test)"}
                </Button>
              </div>
            </div>
          )}
        </Card>
        {result && (
          <Card>
            <h2 className="mb-2 text-base font-semibold">{result.ok ? "Payment verified" : "Not completed"}</h2>
            {result.ok ? (
              <div className="text-sm">
                <p>Order {result.orderId}</p>
                <p>Payment {result.paymentId}</p>
                {result.payment && (
                  <p>
                    Status: {result.payment.status} - {result.payment.method} - {((result.payment.amount || 0) / 100).toFixed(2)}{" "}
                    {result.payment.currency}
                  </p>
                )}
              </div>
            ) : (
              <p className="text-sm">{result.message}</p>
            )}
          </Card>
        )}
      </main>
    </div>
  );
}
