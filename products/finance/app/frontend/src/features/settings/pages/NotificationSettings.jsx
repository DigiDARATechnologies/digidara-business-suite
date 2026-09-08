import React, { useEffect, useState } from 'react';
import { FiBell, FiSave } from 'react-icons/fi';
import { getReminderSettings, updateReminderSettings } from '../services/reminderSettingsService';
import { useAuth } from '../../../context/AuthContext'; import { useToast } from '../../../context/ToastContext';

const Toggle = ({ enabled, onToggle, disabled }) => <button type="button" disabled={disabled} onClick={onToggle} className={`relative inline-flex h-6 w-11 items-center rounded-full transition ${enabled ? 'bg-[#674BD8]' : 'bg-slate-200'} disabled:opacity-50`}><span className={`h-4 w-4 rounded-full bg-white shadow transition-transform ${enabled ? 'translate-x-6' : 'translate-x-1'}`} /></button>;
const fields = [
  ['daysBeforeDue', 'Days before due', 0, 90], ['initialOverdueDays', 'First overdue reminder (days)', 1, 90],
  ['repeatOverdueIntervalDays', 'Repeat overdue every (days)', 1, 90], ['maxOverdueReminders', 'Maximum overdue reminders', 1, 50],
];
export default function NotificationSettings() {
  const { user } = useAuth(); const { addToast } = useToast(); const [settings, setSettings] = useState(null); const [loading, setLoading] = useState(true); const [saving, setSaving] = useState(false);
  const editable = user?.role === 'Admin';
  useEffect(() => { getReminderSettings().then(setSettings).catch((error) => addToast(error.response?.data?.message || 'Could not load reminder settings.', 'error')).finally(() => setLoading(false)); }, [addToast]);
  const set = (key, value) => setSettings((current) => ({ ...current, [key]: value }));
  const save = async () => { setSaving(true); try { setSettings(await updateReminderSettings(settings)); addToast('Reminder settings saved.', 'success'); } catch (error) { addToast(error.response?.data?.message || 'Could not save reminder settings.', 'error'); } finally { setSaving(false); } };
  if (loading) return <div className="rounded-2xl border bg-white p-6">Loading reminder settings…</div>;
  if (!settings) return <div className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-rose-700">Reminder settings are unavailable.</div>;
  const toggles = [['invoiceRemindersEnabled', 'Enable invoice reminders'], ['reminderOnDueDate', 'Reminder on due date'], ['internalNotificationEnabled', 'Internal notifications'], ['customerEmailEnabled', 'Customer email reminders']];
  return <div className="max-w-3xl space-y-6 pb-8">
    <div className="rounded-[20px] border border-[#ECE6FF] bg-white p-6"><div className="flex items-center gap-3"><span className="rounded-xl bg-[#EBE7FF] p-3 text-[#5B3FE6]"><FiBell /></span><div><h1 className="text-3xl font-black">Invoice Reminder Settings</h1><p className="text-slate-500">Configure the Invoice Collection Agent’s global reminder rules.</p></div></div></div>
    <div className="rounded-[20px] border border-[#ECE6FF] bg-white p-6 space-y-5">
      {toggles.map(([key, label]) => <div key={key} className="flex items-center justify-between border-b border-slate-100 pb-4"><span className="font-bold text-slate-800">{label}</span><Toggle disabled={!editable} enabled={settings[key]} onToggle={() => set(key, !settings[key])} /></div>)}
      <div className="grid gap-4 sm:grid-cols-2">{fields.map(([key, label, min, max]) => <label key={key} className="text-sm font-bold text-slate-700">{label}<input disabled={!editable} type="number" min={min} max={max} value={settings[key]} onChange={(event) => set(key, Number(event.target.value))} className="mt-2 h-11 w-full rounded-xl border border-slate-300 px-3 disabled:bg-slate-100" /></label>)}</div>
      {editable ? <button type="button" disabled={saving} onClick={save} className="inline-flex h-11 items-center gap-2 rounded-xl bg-[#6D4AFF] px-5 font-bold text-white disabled:opacity-60"><FiSave />{saving ? 'Saving…' : 'Save settings'}</button> : <p className="text-sm text-slate-500">Only an Admin can change global reminder settings.</p>}
    </div>
  </div>;
}
