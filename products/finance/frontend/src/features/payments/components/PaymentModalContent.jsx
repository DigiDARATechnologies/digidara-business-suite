import React, { useEffect, useRef, useState } from 'react';
import { FiClock, FiCreditCard, FiRotateCcw } from 'react-icons/fi';
import ActionButton from '../../../components/ui/ActionButton';

const methods = ['Cash', 'UPI', 'Bank Transfer', 'Card', 'Cheque', 'Other'];
const inr = (value) => `Rs. ${Number(value || 0).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const date = (value) => value ? new Date(value).toLocaleDateString('en-IN') : 'Not recorded';

export default function PaymentModalContent({ title, balanceDue, loadHistory, recordPayment, reversePayment, onCompleted, onCancel }) {
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [reversingId, setReversingId] = useState(null);
  const [reverseReason, setReverseReason] = useState('');
  const [error, setError] = useState('');
  const maxPayable = Number(balanceDue) || 0;
  const [form, setForm] = useState({ amount: '', paymentDate: new Date().toISOString().slice(0, 10), paymentMethod: 'Bank Transfer', referenceNumber: '', notes: '' });
  const idempotencyKey = useRef(null);

  const updateForm = (values) => {
    idempotencyKey.current = null;
    setForm(values);
  };

  const updateAmount = (value) => {
    if (value === '') {
      updateForm({ ...form, amount: '' });
      return;
    }
    const next = Math.max(0, Math.min(Number(value) || 0, maxPayable));
    updateForm({ ...form, amount: String(next) });
  };

  useEffect(() => {
    let active = true;
    loadHistory()
      .then((data) => { if (active) setHistory(data.payments || []); })
      .catch((err) => { if (active) setError(err.response?.data?.message || 'Payment history could not be loaded.'); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [loadHistory]);

  const submit = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError('');
    try {
      if (Number(form.amount) > maxPayable) {
        setError(`Payment amount cannot be more than the balance due of ${inr(maxPayable)}.`);
        setSaving(false);
        return;
      }
      idempotencyKey.current ||= globalThis.crypto?.randomUUID?.() || `payment-${Date.now()}-${Math.random().toString(36).slice(2)}`;
      await recordPayment({ ...form, amount: Number(form.amount) }, idempotencyKey.current);
      onCompleted();
    } catch (err) {
      setError(err.response?.data?.message || 'Payment could not be recorded.');
      setSaving(false);
    }
  };

  const reverse = async (paymentId) => {
    if (!reversePayment) return;
    if (!reverseReason.trim()) {
      setError('Enter a reason before removing paid amount.');
      return;
    }
    setReversingId(paymentId);
    setError('');
    try {
      await reversePayment(paymentId, reverseReason.trim());
      onCompleted();
    } catch (err) {
      setError(err.response?.data?.message || 'Paid amount could not be removed.');
      setReversingId(null);
    }
  };

  return (
    <div className="space-y-5">
      <div className="rounded-xl bg-violet-50 p-3">
        <p className="text-xs font-black uppercase tracking-wide text-violet-700">{title}</p>
        <p className="mt-1 text-xl font-black text-slate-950">Balance due: {inr(balanceDue)}</p>
      </div>

      {error && <p className="rounded-xl bg-rose-50 p-3 text-sm font-semibold text-rose-700">{error}</p>}

      {Number(balanceDue) > 0 && (
        <form onSubmit={submit} className="grid gap-3 sm:grid-cols-2">
          <label className="text-xs font-bold text-slate-600">
            Amount
            <input required min="0.01" max={maxPayable} step="0.01" type="number" value={form.amount} onChange={(event) => updateAmount(event.target.value)} onBlur={() => updateAmount(form.amount)} className="mt-1 h-10 w-full rounded-lg border border-slate-200 px-3 text-sm" />
            <span className="mt-1 block text-[11px] font-black text-violet-700">Maximum allowed: {inr(maxPayable)}</span>
          </label>
          <label className="text-xs font-bold text-slate-600">
            Payment date
            <input required type="date" value={form.paymentDate} onChange={(event) => updateForm({ ...form, paymentDate: event.target.value })} className="mt-1 h-10 w-full rounded-lg border border-slate-200 px-3 text-sm" />
          </label>
          <label className="text-xs font-bold text-slate-600">
            Method
            <select value={form.paymentMethod} onChange={(event) => updateForm({ ...form, paymentMethod: event.target.value })} className="mt-1 h-10 w-full rounded-lg border border-slate-200 px-3 text-sm">{methods.map((method) => <option key={method}>{method}</option>)}</select>
          </label>
          <label className="text-xs font-bold text-slate-600">
            Reference number
            <input maxLength="255" value={form.referenceNumber} onChange={(event) => updateForm({ ...form, referenceNumber: event.target.value })} className="mt-1 h-10 w-full rounded-lg border border-slate-200 px-3 text-sm" />
          </label>
          <label className="text-xs font-bold text-slate-600 sm:col-span-2">
            Notes
            <textarea maxLength="2000" value={form.notes} onChange={(event) => updateForm({ ...form, notes: event.target.value })} className="mt-1 min-h-20 w-full rounded-lg border border-slate-200 p-3 text-sm" />
          </label>
          <div className="flex justify-end gap-2 sm:col-span-2">
            <ActionButton variant="secondary" type="button" onClick={onCancel}>Cancel</ActionButton>
            <ActionButton type="submit" icon={FiCreditCard} disabled={saving}>{saving ? 'Recording...' : 'Record payment'}</ActionButton>
          </div>
        </form>
      )}

      <section className="border-t border-slate-100 pt-4">
        <h3 className="flex items-center gap-2 text-sm font-black text-slate-900"><FiClock /> Payment history</h3>
        {loading ? <p className="mt-2 text-sm text-slate-500">Loading history...</p> : history.length ? (
          <div className="mt-2 max-h-64 space-y-2 overflow-y-auto">
            {reversePayment && (
              <label className="block rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs font-bold text-amber-800">
                Reason to remove paid amount
                <textarea value={reverseReason} onChange={(event) => setReverseReason(event.target.value)} className="mt-2 min-h-16 w-full rounded-lg border border-amber-200 bg-white p-2 text-sm font-semibold text-slate-800 outline-none focus:border-amber-400 focus:ring-2 focus:ring-amber-100" placeholder="Example: duplicate entry or wrong receipt amount" />
              </label>
            )}
            {history.map((payment) => (
              <div key={payment.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-100 p-3 text-xs">
                <span><strong>{inr(payment.amount)}</strong><br />{date(payment.paymentDate)} - {payment.paymentMethod}</span>
                <div className="flex items-center gap-2">
                  <span className={payment.status === 'completed' ? 'font-black text-green-700' : 'font-black text-rose-700'}>{payment.status}</span>
                  {reversePayment && payment.status === 'completed' && (
                    <button type="button" onClick={() => reverse(payment.id)} disabled={reversingId === payment.id} className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2 py-1 font-black text-rose-700 disabled:opacity-60">
                      <FiRotateCcw size={12} /> {reversingId === payment.id ? 'Removing...' : 'Remove'}
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        ) : <p className="mt-2 text-sm text-slate-500">No transaction-level payments recorded.</p>}
      </section>
    </div>
  );
}
