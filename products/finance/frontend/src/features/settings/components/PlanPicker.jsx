import React, { useEffect, useState } from 'react';
import { FiCheck } from 'react-icons/fi';
import { getPlans, startCheckout } from '../services/saasService';

const LIMIT_LABELS = {
  users: (v) => `${v} user${v === 1 ? '' : 's'}`,
  projects: (v) => `${v} projects`,
  file_storage_mb: (v) => `${Math.round(v / 1000)} GB file storage`,
};

function planLines(plan) {
  const lines = [plan.description];
  Object.entries(LIMIT_LABELS).forEach(([key, label]) => {
    const value = plan.limits?.[key];
    if (value != null) lines.push(label(value));
    else if (key === 'projects') lines.push('Unlimited projects & contracts');
  });
  lines.push('Unlimited invoices, payments & expenses');
  return lines.filter(Boolean);
}

export default function PlanPicker({ currentSlug, currentStatus }) {
  const [plans, setPlans] = useState([]);
  const [onlinePayment, setOnlinePayment] = useState(false);
  const [busy, setBusy] = useState(null);
  const [message, setMessage] = useState(null);

  useEffect(() => {
    getPlans()
      .then((res) => { setPlans(res.data || []); setOnlinePayment(Boolean(res.onlinePayment)); })
      .catch(() => setMessage('Could not load plans.'));
  }, []);

  const choose = async (plan) => {
    setBusy(plan.slug);
    setMessage(null);
    try {
      const res = await startCheckout(plan.id);
      if (res.url) window.location.assign(res.url);
      else setMessage('Checkout started — complete the payment in the Razorpay window.');
    } catch (err) {
      setMessage(err?.response?.data?.message || 'Checkout failed. Please try again.');
    } finally {
      setBusy(null);
    }
  };

  const onPaidPlan = currentStatus === 'ACTIVE' && plans.some((p) => p.slug === currentSlug);

  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <h2 className="text-xl font-black text-slate-900">Plans</h2>
      <p className="mt-1 text-sm text-slate-500">Monthly billing. Prices exclude 18% GST. Annual billing (12 months for the price of 10) on request.</p>
      {message && <p className="mt-3 rounded-lg bg-amber-50 px-4 py-2 text-sm text-amber-800">{message}</p>}
      <div className="mt-5 grid grid-cols-1 gap-5 md:grid-cols-3">
        {plans.map((plan) => {
          const current = plan.slug === currentSlug && currentStatus === 'ACTIVE';
          return (
            <div key={plan.slug} className={`relative flex flex-col rounded-2xl border p-6 ${plan.slug === 'pro' ? 'border-fuchsia-500 ring-1 ring-fuchsia-500' : 'border-slate-200'}`}>
              {plan.slug === 'pro' && (
                <span className="absolute -top-3 left-1/2 -translate-x-1/2 rounded-full bg-fuchsia-600 px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-white">Recommended</span>
              )}
              <p className="text-sm font-bold text-fuchsia-700">{plan.name}</p>
              <p className="mt-2 text-3xl font-black text-slate-900">₹{plan.price.toLocaleString('en-IN')}<span className="text-sm font-semibold text-slate-500">/month</span></p>
              <ul className="my-4 flex-1 space-y-2 text-sm text-slate-600">
                {planLines(plan).map((line) => (
                  <li key={line} className="flex items-start gap-2"><FiCheck className="mt-0.5 shrink-0 text-emerald-600" />{line}</li>
                ))}
              </ul>
              <button
                type="button"
                onClick={() => choose(plan)}
                disabled={current || onPaidPlan || !onlinePayment || busy !== null}
                className="rounded-xl bg-fuchsia-600 px-4 py-3 text-sm font-bold text-white transition hover:bg-fuchsia-700 disabled:cursor-not-allowed disabled:opacity-40"
              >
                {current ? 'Current plan' : busy === plan.slug ? 'Opening checkout…' : !onlinePayment ? 'Contact DigiDARA to subscribe' : onPaidPlan ? 'Cancel current plan to switch' : `Choose ${plan.name}`}
              </button>
            </div>
          );
        })}
      </div>
      {!onlinePayment && plans.length > 0 && <p className="mt-4 text-xs text-slate-500">Online payment is opening soon. To choose a plan, contact DigiDARA.</p>}
    </section>
  );
}
