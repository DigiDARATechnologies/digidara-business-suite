import React, { useEffect, useState } from "react";
import ActionButton from "../../../components/ui/ActionButton";
import { getResponsibleUsers } from "../services/subscriptionService";

const blank = {
  name: "",
  vendor: "",
  category: "Software",
  frequency: "Monthly",
  customIntervalDays: "",
  cost: "",
  currency: "INR",
  startDate: "",
  nextRenewalDate: "",
  expiryDate: "",
  autoRenew: false,
  paymentMethod: "",
  responsibleUserId: "",
  responsibleEmail: "",
  subscribedMobile: "",
  department: "",
  remindersEnabled: true,
  cancellationNoticeDays: "",
  notes: "",
};

export default function SubscriptionForm({ value, onSave, onCancel }) {
  const initialMode = value?.responsibleUserId ? String(value.responsibleUserId) : "custom";
  const [form, setForm] = useState({ ...blank, ...value });
  const [recipientMode, setRecipientMode] = useState(initialMode);
  const [users, setUsers] = useState([]);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => { getResponsibleUsers().then(setUsers).catch(() => {}); }, []);

  const field = (key) => ({
    value: form[key] ?? "",
    onChange: (event) => setForm({ ...form, [key]: event.target.type === "checkbox" ? event.target.checked : event.target.value }),
  });

  const submit = async (event) => {
    event.preventDefault();
    if (submitting) return;
    setError("");
    setSubmitting(true);
    try {
      await onSave({
        ...form,
        cost: Number(form.cost),
        customIntervalDays: form.frequency === "Custom" ? Number(form.customIntervalDays) : null,
        responsibleUserId: recipientMode === "custom" ? null : Number(recipientMode),
        responsibleEmail: form.responsibleEmail.trim() || null,
        subscribedMobile: form.subscribedMobile.trim() || null,
        cancellationNoticeDays: form.cancellationNoticeDays ? Number(form.cancellationNoticeDays) : null,
        expiryDate: form.expiryDate || null,
      });
    } catch (err) {
      setError(err.response?.data?.message || err.message);
      setSubmitting(false);
    }
  };

  const cls = "mt-1 h-10 w-full rounded-xl border border-slate-300 px-3 text-sm font-semibold text-slate-800 outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-100";

  return (
    <form onSubmit={submit} className="grid gap-4 md:grid-cols-2">
      {error && <p className="md:col-span-2 rounded-xl bg-rose-50 p-3 text-sm font-bold text-rose-700">{error}</p>}

      <label className="text-sm font-bold text-slate-700">Name<input required className={cls} {...field("name")} /></label>
      <label className="text-sm font-bold text-slate-700">Vendor<input required className={cls} {...field("vendor")} /></label>
      <label className="text-sm font-bold text-slate-700">Category<input required className={cls} {...field("category")} /></label>
      <label className="text-sm font-bold text-slate-700">Frequency<select className={cls} {...field("frequency")}>{["Monthly", "Quarterly", "Half-Yearly", "Yearly", "Custom"].map((item) => <option key={item}>{item}</option>)}</select></label>
      {form.frequency === "Custom" && <label className="text-sm font-bold text-slate-700">Interval days<input required min="1" type="number" className={cls} {...field("customIntervalDays")} /></label>}
      <label className="text-sm font-bold text-slate-700">Cost<input required min="0.01" step="0.01" type="number" className={cls} {...field("cost")} /></label>
      <label className="text-sm font-bold text-slate-700">Currency<select className={cls} {...field("currency")}>{["INR", "USD"].map((item) => <option key={item}>{item}</option>)}</select></label>
      <label className="text-sm font-bold text-slate-700">Start date<input required type="date" className={cls} {...field("startDate")} /></label>
      <label className="text-sm font-bold text-slate-700">Next renewal<input required type="date" className={cls} {...field("nextRenewalDate")} /></label>
      <label className="text-sm font-bold text-slate-700">Expiry date<input type="date" className={cls} {...field("expiryDate")} /></label>

      <div className="md:col-span-2 rounded-2xl border border-violet-200 bg-violet-50 p-4">
        <p className="text-xs font-black uppercase tracking-wide text-violet-700">Subscribed contact</p>
        <div className="mt-3 grid gap-4 md:grid-cols-2">
          <label className="text-sm font-bold text-slate-700">
            Contact owner
            <select required className={cls} value={recipientMode} onChange={(event) => setRecipientMode(event.target.value)}>
              <option value="custom">Use subscribed contact</option>
              {users.filter((item) => item.status === "Active").map((item) => <option value={item.id} key={item.id}>{item.username} ({item.email})</option>)}
            </select>
          </label>
          <label className="text-sm font-bold text-slate-700">
            Subscribed email
            <input type="email" placeholder="accounts@example.com" autoComplete="email" className={cls} {...field("responsibleEmail")} />
          </label>
          <label className="text-sm font-bold text-slate-700">
            Subscribed mobile
            <input type="tel" placeholder="+91 98765 43210" autoComplete="tel" className={cls} {...field("subscribedMobile")} />
          </label>
        </div>
        <p className="mt-2 text-xs font-bold text-violet-700">The same email can be reused for multiple subscriptions. Add email for mail reminders; mobile is stored as contact information.</p>
      </div>

      <label className="text-sm font-bold text-slate-700">Department<input className={cls} {...field("department")} /></label>
      <label className="text-sm font-bold text-slate-700">Payment descriptor<input placeholder="Corporate Visa ending 1234" className={cls} {...field("paymentMethod")} /></label>
      <label className="text-sm font-bold text-slate-700">Cancellation notice days<input min="0" type="number" className={cls} {...field("cancellationNoticeDays")} /></label>
      <label className="flex items-center gap-2 rounded-xl border border-slate-200 px-3 text-sm font-bold text-slate-700"><input type="checkbox" {...field("autoRenew")} /> Auto renew</label>
      <label className="flex items-center gap-2 rounded-xl border border-slate-200 px-3 text-sm font-bold text-slate-700"><input type="checkbox" {...field("remindersEnabled")} /> Reminders enabled</label>
      <label className="md:col-span-2 text-sm font-bold text-slate-700">Notes<textarea className="mt-1 min-h-24 w-full rounded-xl border border-slate-300 p-3 text-sm font-semibold text-slate-800 outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-100" {...field("notes")} /></label>
      <div className="md:col-span-2 flex justify-end gap-2">
        <ActionButton type="button" variant="secondary" disabled={submitting} onClick={onCancel}>Cancel</ActionButton>
        <ActionButton type="submit" disabled={submitting}>{submitting ? "Saving..." : "Save subscription"}</ActionButton>
      </div>
    </form>
  );
}
