import { useEffect, useState } from 'react';
import { FiBookOpen, FiCheckCircle, FiToggleLeft, FiToggleRight } from 'react-icons/fi';
import PageHeader from '../../../components/ui/PageHeader';
import api from '../../../services/api';
import { useAuth } from '../../../context/AuthContext';

export default function ModuleSettings() {
  const { user, refreshUser } = useAuth();
  const [enabled, setEnabled] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState('');

  useEffect(() => {
    api.get('/settings/modules')
      .then(({ data }) => setEnabled(Boolean(data.studentsModuleEnabled)))
      .catch(() => setMessage('Unable to load module settings.'))
      .finally(() => setLoading(false));
  }, []);

  const save = async () => {
    const next = !enabled;
    setSaving(true);
    setMessage('');
    try {
      const { data } = await api.put('/settings/modules', { studentsModuleEnabled: next });
      setEnabled(Boolean(data.studentsModuleEnabled));
      await refreshUser();
      setMessage(next ? 'Students module enabled for your organization.' : 'Students module disabled. Existing student records were retained.');
    } catch (error) {
      setMessage(error.response?.data?.message || 'Unable to update the Students module.');
    } finally {
      setSaving(false);
    }
  };

  if (user?.role !== 'Admin') return <div className="rounded-2xl border border-amber-200 bg-amber-50 p-6 text-amber-900">Only organization administrators can manage modules.</div>;

  return (
    <div className="space-y-6">
      <PageHeader tone="violet" eyebrow="Organization" title="Modules" description="Enable optional capabilities for this organization without affecting other Finance modules." />
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-5 sm:flex-row sm:items-start sm:justify-between">
          <div className="flex gap-4">
            <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-violet-100 text-violet-700"><FiBookOpen size={23} /></span>
            <div>
              <h2 className="text-lg font-black text-slate-950">Students</h2>
              <p className="mt-1 max-w-2xl text-sm leading-6 text-slate-600">Manage student records, fees, student invoices, and fee reminders. This optional module is hidden for organizations that do not use student workflows.</p>
              {enabled && <p className="mt-3 inline-flex items-center gap-1.5 text-xs font-bold text-emerald-700"><FiCheckCircle /> Active for this organization</p>}
            </div>
          </div>
          <button type="button" disabled={loading || saving} onClick={save} className={`inline-flex min-h-11 shrink-0 items-center justify-center gap-2 rounded-xl px-4 text-sm font-black text-white transition disabled:cursor-not-allowed disabled:opacity-60 ${enabled ? 'bg-slate-700 hover:bg-slate-800' : 'bg-violet-600 hover:bg-violet-700'}`}>
            {enabled ? <FiToggleRight size={20} /> : <FiToggleLeft size={20} />}
            {loading ? 'Loading…' : saving ? 'Saving…' : enabled ? 'Disable Students' : 'Enable Students'}
          </button>
        </div>
        {message && <p className={`mt-5 rounded-xl px-4 py-3 text-sm font-semibold ${message.startsWith('Unable') ? 'bg-rose-50 text-rose-700' : 'bg-emerald-50 text-emerald-700'}`}>{message}</p>}
      </section>
    </div>
  );
}
