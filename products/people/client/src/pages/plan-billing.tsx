import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Layout } from "@/components/layout";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

type Plan = {
  code: string;
  name: string;
  price_paise: number;
  employees: number;
  extra_employee_paise: number;
  payroll: boolean;
  exit: boolean;
  integrations: boolean;
};

type Subscription = {
  status: string;
  plan_code: string;
  read_only: boolean;
  period_end: string | null;
  limits: { employees: number | null };
  usage: { employees: number };
  online_payment: boolean;
};

declare global {
  interface Window {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    Razorpay?: any;
  }
}

const rupees = (paise: number) => `₹${(paise / 100).toLocaleString("en-IN")}`;

function features(plan: Plan): string[] {
  return [
    `${plan.employees} employees included · extra ${rupees(plan.extra_employee_paise)}/employee`,
    "Employee records, documents & self-service app",
    "Attendance, leave & office check-in",
    plan.payroll ? "Full payroll with PF / ESI / PT / TDS" : "Payroll — available on Pro",
    plan.exit ? "Resignation & exit workflow" : "",
    plan.integrations ? "Integrations & data sync (API)" : "",
  ].filter(Boolean);
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetchWithAuth(`/api/billing${path}`, init);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || data.message || "Request failed");
  return data as T;
}

function loadCheckout(): Promise<void> {
  if (window.Razorpay) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.onload = () => resolve();
    script.onerror = () => reject(new Error("Could not load the payment window."));
    document.body.appendChild(script);
  });
}

const STATUS: Record<string, string> = {
  legacy: "Unlimited (early workspace)",
  trialing: "Free trial",
  active: "Active",
  past_due: "Payment due",
  expired: "Ended — choose a plan",
  cancelled: "Cancelled",
  halted: "Payment failed",
};

export default function PlanBilling() {
  const [plans, setPlans] = useState<Plan[]>([]);
  const [sub, setSub] = useState<Subscription | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = () =>
    Promise.all([call<{ plans: Plan[] }>("/plans"), call<Subscription>("/subscription")])
      .then(([p, s]) => { setPlans(p.plans); setSub(s); })
      .catch((e) => toast.error(e.message));

  useEffect(() => { load(); }, []);

  async function choose(plan: Plan) {
    setBusy(plan.code);
    try {
      const res = await call<{ razorpay_subscription_id: string; razorpay_key_id: string }>("/checkout", {
        method: "POST",
        body: JSON.stringify({ plan_code: plan.code }),
      });
      await loadCheckout();
      new window.Razorpay({
        key: res.razorpay_key_id,
        subscription_id: res.razorpay_subscription_id,
        name: "DigiDARA People",
        description: `${plan.name} plan`,
        handler: () => { toast.success("Payment received — your plan activates in a moment."); setTimeout(load, 4000); },
      }).open();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Checkout failed");
    } finally {
      setBusy(null);
    }
  }

  async function cancel() {
    if (!window.confirm("Cancel your plan? It stays active until the end of the current billing period.")) return;
    try {
      const res = await call<{ message: string }>("/cancel", { method: "POST" });
      toast.success(res.message);
      load();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Cancel failed");
    }
  }

  const live = sub?.status === "active" || sub?.status === "past_due";
  const current = plans.find((p) => p.code === sub?.plan_code);

  return (
    <Layout>
      <div className="space-y-6 p-4 sm:p-6">
        <div>
          <h1 className="text-2xl font-bold">Plan &amp; Billing</h1>
          <p className="text-sm text-muted-foreground">Monthly billing. Prices exclude 18% GST. Annual billing (12 months for the price of 10) on request.</p>
        </div>

        {sub && (
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0">
              <CardTitle>{sub.status === "legacy" ? "Early workspace" : `${current?.name ?? "Pro"} ${sub.status === "trialing" ? "trial" : "plan"}`}</CardTitle>
              <Badge variant={sub.read_only || sub.status === "past_due" ? "destructive" : "secondary"}>{STATUS[sub.status] ?? sub.status}</Badge>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              {sub.status === "legacy" && <p>Your workspace predates billing and has unlimited access. Choose a plan whenever you're ready.</p>}
              {sub.status === "trialing" && sub.period_end && <p>Trial ends {new Date(sub.period_end + "Z").toLocaleDateString()} — Pro features included.</p>}
              {live && sub.period_end && <p>Renews {new Date(sub.period_end + "Z").toLocaleDateString()}.</p>}
              {sub.read_only && <p className="font-medium text-destructive">Your workspace is read-only until you choose a plan below.</p>}
              <p>
                Employees: <strong>{sub.usage.employees}{sub.limits.employees != null ? ` / ${sub.limits.employees}` : ""}</strong>
              </p>
              {live && <Button variant="outline" onClick={cancel}>Cancel plan</Button>}
            </CardContent>
          </Card>
        )}

        <div className="grid gap-4 md:grid-cols-3">
          {plans.map((plan) => {
            const isCurrent = live && plan.code === sub?.plan_code;
            return (
              <Card key={plan.code} className={plan.code === "pro" ? "border-2 border-primary" : ""}>
                <CardHeader className="flex flex-row items-center justify-between space-y-0">
                  <CardTitle>{plan.name}</CardTitle>
                  {plan.code === "pro" && <Badge>Recommended</Badge>}
                </CardHeader>
                <CardContent className="flex flex-col gap-4">
                  <p className="text-3xl font-black">{rupees(plan.price_paise)}<span className="text-sm font-medium text-muted-foreground">/month</span></p>
                  <ul className="list-disc space-y-1 pl-5 text-sm text-muted-foreground">
                    {features(plan).map((f) => <li key={f}>{f}</li>)}
                  </ul>
                  <Button disabled={isCurrent || live || !sub?.online_payment || busy !== null} onClick={() => choose(plan)}>
                    {isCurrent ? "Current plan" : busy === plan.code ? "Opening checkout…" : !sub?.online_payment ? "Contact DigiDARA to subscribe" : live ? "Cancel current plan to switch" : `Choose ${plan.name}`}
                  </Button>
                </CardContent>
              </Card>
            );
          })}
        </div>
        <p className="text-xs text-muted-foreground">Performance reviews, expenses, assets and SSO are coming soon to Premium.</p>
      </div>
    </Layout>
  );
}
