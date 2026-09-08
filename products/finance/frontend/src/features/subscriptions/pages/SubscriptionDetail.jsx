import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import ActionButton from '../../../components/ui/ActionButton';
import LoadingState from '../../../components/ui/LoadingState';
import Modal from '../../../components/ui/Modal';
import SubscriptionForm from '../components/SubscriptionForm';
import { getSubscription, subscriptionAction, updateSubscription } from '../services/subscriptionService';
import { useAuth } from '../../../context/AuthContext';

export default function SubscriptionDetail() {
  const { id } = useParams(); const { user } = useAuth(); const admin = user?.role === 'Admin';
  const [row, setRow] = useState(null); const [edit, setEdit] = useState(false); const [error, setError] = useState(''); const [success, setSuccess] = useState(''); const [processing, setProcessing] = useState('');
  const load = async () => { try { setError(''); setRow(await getSubscription(id)); } catch (e) { setError(e.response?.data?.message || e.message); } };
  useEffect(() => { let active = true; getSubscription(id).then((data) => { if (active) setRow(data); }).catch((e) => { if (active) setError(e.response?.data?.message || e.message); }); return () => { active = false; }; }, [id]);
  const act = async (action, data = {}) => { if (processing) return; setProcessing(action); setError(''); setSuccess(''); try { await subscriptionAction(id, action, data); await load(); setSuccess(action === 'payments' ? 'Renewal payment recorded. The Expense and next renewal date are updated.' : 'Subscription updated successfully.'); } catch (e) { setError(e.response?.data?.message || e.message); } finally { setProcessing(''); } };
  if (!row && !error) return <LoadingState text="Loading subscription..." />;
  if (error && !row) return <p className="rounded-xl bg-rose-50 p-4 text-rose-700">{error}</p>;
  const money = `${row.currency} ${Number(row.cost).toLocaleString('en-IN')}`;
  return <div className="space-y-5">
    <Link to="/subscriptions" className="text-sm font-bold text-violet-700">← All subscriptions</Link>
    {error && <p className="rounded-xl bg-rose-50 p-3 font-semibold text-rose-700">{error}</p>}{success && <p className="rounded-xl bg-emerald-50 p-3 font-semibold text-emerald-700">{success}</p>}
    <section className="rounded-2xl border bg-white p-6"><div className="flex flex-wrap justify-between gap-4"><div><p className="text-xs font-bold uppercase text-violet-600">{row.urgency}</p><h1 className="text-3xl font-black">{row.name}</h1><p className="text-slate-500">{row.vendor} · {row.category}</p></div><div className="flex flex-wrap gap-2"><ActionButton disabled={!!processing} variant="secondary" onClick={() => setEdit(true)}>Edit</ActionButton><ActionButton disabled={!!processing} variant="secondary" onClick={() => act('review')}>{processing === 'review' ? 'Reviewing…' : 'Mark reviewed'}</ActionButton>{row.status !== 'Cancelled' && <ActionButton disabled={!!processing} onClick={() => act('payments')}>{processing === 'payments' ? 'Recording payment…' : 'Record renewal payment'}</ActionButton>}{admin && row.status === 'Active' && <ActionButton disabled={!!processing} variant="secondary" onClick={() => act('pause')}>Pause</ActionButton>}{admin && row.status === 'Paused' && <ActionButton disabled={!!processing} variant="secondary" onClick={() => act('resume')}>Resume</ActionButton>}{admin && row.status !== 'Cancelled' && <ActionButton disabled={!!processing} variant="danger" onClick={() => act('cancel')}>Cancel</ActionButton>}</div></div></section>
    <div className="grid gap-4 md:grid-cols-3"><article className="rounded-2xl border bg-white p-5"><p className="text-xs uppercase text-slate-500">Cost</p><p className="text-2xl font-black">{money}</p><p className="text-sm text-slate-500">{row.frequency}</p></article><article className="rounded-2xl border bg-white p-5"><p className="text-xs uppercase text-slate-500">Next renewal</p><p className="text-2xl font-black">{row.nextRenewalDate}</p><p className="text-sm text-slate-500">{row.daysUntilRenewal} days</p></article><article className="rounded-2xl border bg-white p-5"><p className="text-xs uppercase text-slate-500">Responsible</p><p className="text-xl font-black">{row.responsibleUser?.username || 'Automatic fallback'}</p><p className="text-sm text-slate-500">{row.department || 'No department'}</p></article></div>
    <section className="rounded-2xl border bg-white p-5"><h2 className="font-black">Renewal payment history</h2>{row.payments?.length ? <ul className="mt-3 divide-y">{row.payments.map((payment) => <li key={payment.id} className="flex justify-between py-3"><span>Period {payment.renewalPeriodKey}</span><span>{payment.expense?.expenseDate} · {row.currency} {Number(payment.expense?.amount || 0).toLocaleString('en-IN')}</span></li>)}</ul> : <p className="mt-2 text-sm text-slate-500">No renewal payment has been recorded.</p>}</section>
    <Modal isOpen={edit} onClose={() => setEdit(false)} title="Edit subscription"><SubscriptionForm value={row} onCancel={() => setEdit(false)} onSave={async (data) => { await updateSubscription(id, data); setEdit(false); await load(); setSuccess('Subscription updated successfully.'); }} /></Modal>
  </div>;
}
