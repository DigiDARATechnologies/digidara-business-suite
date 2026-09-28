import React, { useEffect, useState } from "react";
import { FiSave } from "react-icons/fi";
import { getInvoiceSettings, updateInvoiceSettings } from "../services/settingsService";

function InvoiceSettings() {
  const [form, setForm] = useState({
    prefix: "INV",
    paymentTerms: "30",
    currency: "INR",
    footerNotes: "Thank you for your business. Please pay within the due date.",
  });
  const [message, setMessage] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let active = true;
    getInvoiceSettings().then((saved) => {
      if (active && saved) setForm((current) => ({ ...current, ...saved }));
    }).catch(() => {});
    return () => { active = false; };
  }, []);

  const handleChange = (event) => { setMessage(""); setForm({ ...form, [event.target.name]: event.target.value }); };
  const handleSubmit = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      const saved = await updateInvoiceSettings(form);
      setForm((current) => ({ ...current, ...saved }));
      setMessage("Invoice settings saved successfully.");
    } catch (err) {
      setMessage("Error saving settings.");
    } finally {
      setSaving(false);
    }
  };
  const inputCls = "px-4 py-2.5 border border-[var(--border)] rounded-xl text-sm text-slate-900 bg-white focus:outline-none focus:ring-2 focus:ring-[var(--purple-500)] focus:border-[var(--purple-600)] transition-all font-semibold";

  return (
    <div className="max-w-2xl space-y-8 pb-8 animate-fade-in">
      <div className="rounded-[20px] border border-[var(--border)] bg-white p-6 shadow-[0_14px_38px_-34px_rgba(36,21,72,0.2)]">
        <h1 className="mb-2 text-3xl font-black tracking-tight text-slate-950">Invoice Settings</h1>
        <p className="font-medium text-slate-500">Customize how your invoices look and behave.</p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-6 rounded-[20px] border border-[var(--border)] bg-white p-8 shadow-[0_18px_46px_-40px_rgba(36,21,72,0.24)]">
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
          <div className="flex flex-col gap-1.5">
            <label className="text-xs font-bold uppercase tracking-wider text-slate-700">Invoice Prefix</label>
            <div className="flex">
              <span className="inline-flex items-center rounded-l-xl border border-r-0 border-[var(--border)] bg-[var(--purple-100)] px-3 text-sm font-bold text-[var(--purple-700)]">e.g.</span>
              <input type="text" name="prefix" value={form.prefix} onChange={handleChange} className="flex-1 rounded-r-xl border border-[var(--border)] bg-white px-4 py-2.5 text-sm font-semibold text-slate-900 transition-all focus:border-[var(--purple-600)] focus:outline-none focus:ring-2 focus:ring-[var(--purple-500)]" />
            </div>
            <p className="text-xs font-medium text-slate-400">Preview: <span className="font-bold text-slate-600">{form.prefix}-2026-001</span></p>
          </div>

          <div className="flex flex-col gap-1.5">
            <label className="text-xs font-bold uppercase tracking-wider text-slate-700">Default Payment Terms</label>
            <select name="paymentTerms" value={form.paymentTerms} onChange={handleChange} className={inputCls}>
              {["7", "15", "30", "45", "60"].map((days) => <option key={days} value={days}>Net {days} Days</option>)}
            </select>
          </div>

          <div className="flex flex-col gap-1.5">
            <label className="text-xs font-bold uppercase tracking-wider text-slate-700">Default Currency</label>
            <select name="currency" value={form.currency} onChange={handleChange} className={inputCls}>
              <option value="INR">INR - Indian Rupee</option>
              <option value="USD">USD - US Dollar</option>
              <option value="EUR">EUR - Euro</option>
            </select>
          </div>
        </div>

        <div className="flex flex-col gap-1.5">
          <label className="text-xs font-bold uppercase tracking-wider text-slate-700">Invoice Footer Notes</label>
          <textarea name="footerNotes" value={form.footerNotes} onChange={handleChange} rows={4} className={`${inputCls} resize-none`} />
        </div>

        {message && <p className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-bold text-emerald-700">{message}</p>}

        <div className="flex justify-end pt-2">
          <button type="submit" disabled={saving} className="flex items-center gap-2 rounded-xl bg-[#674BD8] px-6 py-2.5 font-bold text-white shadow-sm transition-colors hover:bg-[#5A3FC8] disabled:opacity-70 disabled:cursor-not-allowed">
            <FiSave size={16} /> {saving ? "Saving..." : "Save Settings"}
          </button>
        </div>
      </form>
    </div>
  );
}

export default InvoiceSettings;
