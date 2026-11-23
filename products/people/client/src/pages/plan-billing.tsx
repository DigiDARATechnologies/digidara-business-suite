import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Layout } from "@/components/layout";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { Check, CreditCard, Shield, Zap, Sparkles } from "lucide-react";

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
    `${plan.employees} employees included (extra ${rupees(plan.extra_employee_paise)}/user)`,
    "Employee records, documents & employee portal",
    "Attendance, GPS check-in & leave management",
    plan.payroll ? "Full payroll with PF, ESI, PT & TDS deduction" : "Basic payroll calculation",
    plan.exit ? "Resignation & exit management workflow" : "",
    plan.integrations ? "REST API & external HR integrations" : "",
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
    script.onerror = () => reject(new Error("Could not load payment gateway."));
    document.body.appendChild(script);
  });
}

const STATUS: Record<string, string> = {
  legacy: "Unlimited Workspace",
  trialing: "Free Trial",
  active: "Active Subscription",
  past_due: "Payment Past Due",
  expired: "Expired",
  cancelled: "Cancelled",
  halted: "Payment Halted",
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
        description: `${plan.name} Subscription`,
        handler: () => { toast.success("Payment confirmed — subscription active."); setTimeout(load, 4000); },
      }).open();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Checkout initialization failed");
    } finally {
      setBusy(null);
    }
  }

  async function cancel() {
    if (!window.confirm("Cancel your current subscription? It remains active until the end of the billing term.")) return;
    try {
      const res = await call<{ message: string }>("/cancel", { method: "POST" });
      toast.success(res.message);
      load();
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Cancellation failed");
    }
  }

  const live = sub?.status === "active" || sub?.status === "past_due";
  const current = plans.find((p) => p.code === sub?.plan_code);

  return (
    <Layout>
      <div className="space-y-6 pb-16">
        <div>
          <h1 className="text-2xl font-bold font-display text-slate-900 tracking-tight">Subscription & Billing</h1>
          <p className="text-slate-500 mt-1 text-xs font-medium">Manage plan tiers, seat capacity, invoices, and payment methods.</p>
        </div>

        {sub && (
          <Card className="bg-white border-slate-200/90 shadow-xs rounded-xl overflow-hidden">
            <CardHeader className="p-4 sm:p-5 border-b border-slate-200/80 flex flex-row items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="h-8 w-8 rounded-lg bg-blue-50 text-blue-600 border border-blue-100 flex items-center justify-center shrink-0">
                  <CreditCard className="h-4 w-4" />
                </div>
                <div>
                  <CardTitle className="text-sm font-bold text-slate-900">
                    {sub.status === "legacy" ? "Early Access Workspace" : `${current?.name ?? "Pro"} Plan`}
                  </CardTitle>
                  <p className="text-xs text-slate-500 mt-0.5">
                    {sub.usage.employees} of {sub.limits.employees != null ? `${sub.limits.employees} seats utilized` : "unlimited seats"}
                  </p>
                </div>
              </div>
              <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold ${
                sub.read_only || sub.status === "past_due" ? "bg-rose-50 text-rose-700 border border-rose-200" : "bg-emerald-50 text-emerald-700 border border-emerald-200"
              }`}>
                <span className={`w-1.5 h-1.5 rounded-full ${sub.read_only ? "bg-rose-500" : "bg-emerald-500 animate-pulse"}`} />
                {STATUS[sub.status] ?? sub.status}
              </span>
            </CardHeader>
            <CardContent className="p-4 sm:p-5 flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 text-xs text-slate-600">
              <div>
                {sub.status === "legacy" && <p>Your organization predates automated billing and enjoys unlimited platform access.</p>}
                {sub.status === "trialing" && sub.period_end && <p>Free trial concludes on {new Date(sub.period_end + "Z").toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })} with full enterprise feature access.</p>}
                {live && sub.period_end && <p>Automatic renewal scheduled for {new Date(sub.period_end + "Z").toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}.</p>}
                {sub.read_only && <p className="font-semibold text-rose-600">Workspace is restricted to read-only mode until a tier is activated.</p>}
              </div>
              {live && (
                <Button variant="outline" size="sm" onClick={cancel} className="h-8 rounded-lg text-xs font-medium border-slate-200 text-rose-600 hover:bg-rose-50">
                  Cancel Subscription
                </Button>
              )}
            </CardContent>
          </Card>
        )}

        <div className="grid gap-5 md:grid-cols-3">
          {plans.map((plan) => {
            const isCurrent = live && plan.code === sub?.plan_code;
            const isPopular = plan.code === "pro";
            return (
              <Card 
                key={plan.code} 
                className={`bg-white rounded-xl shadow-xs overflow-hidden flex flex-col transition-all relative ${
                  isPopular ? "border-2 border-blue-600 shadow-sm" : "border border-slate-200/90"
                }`}
              >
                {isPopular && (
                  <div className="bg-blue-600 text-white text-[11px] font-bold text-center py-1 uppercase tracking-wider">
                    Recommended Tier
                  </div>
                )}
                <CardHeader className="p-5 border-b border-slate-100">
                  <div className="flex justify-between items-center">
                    <CardTitle className="text-lg font-bold text-slate-900">{plan.name}</CardTitle>
                    {isCurrent && (
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                        Current Tier
                      </span>
                    )}
                  </div>
                  <div className="mt-3">
                    <span className="text-3xl font-extrabold text-slate-900 font-display tabular-nums">
                      {rupees(plan.price_paise)}
                    </span>
                    <span className="text-xs text-slate-500 font-normal ml-1">/ month</span>
                  </div>
                </CardHeader>
                <CardContent className="p-5 flex-1 flex flex-col justify-between">
                  <ul className="space-y-2.5 text-xs text-slate-600 mb-6">
                    {features(plan).map((f) => (
                      <li key={f} className="flex items-start gap-2">
                        <Check className="h-4 w-4 text-emerald-600 shrink-0 mt-0.5" />
                        <span>{f}</span>
                      </li>
                    ))}
                  </ul>
                  <Button 
                    disabled={isCurrent || live || !sub?.online_payment || busy !== null} 
                    onClick={() => choose(plan)}
                    className={`w-full h-9 rounded-lg text-xs font-semibold shadow-xs ${
                      isPopular 
                        ? "bg-blue-600 hover:bg-blue-700 text-white" 
                        : "bg-slate-900 hover:bg-slate-800 text-white"
                    }`}
                  >
                    {isCurrent ? "Active Plan" : busy === plan.code ? "Launching Payment..." : !sub?.online_payment ? "Contact Sales" : live ? "Switch Tier" : `Select ${plan.name}`}
                  </Button>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </div>
    </Layout>
  );
}