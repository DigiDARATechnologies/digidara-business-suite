import React, { useEffect, useState } from 'react';
import FormInput from '../../../components/common/FormInput';
import { getClients } from '../../clients/services/clientService';

const validate = (data) => {
  const errors = {};
  if (!data.projectName?.trim()) errors.projectName = 'Project name is required.';
  if (!data.clientId) errors.clientId = 'Please select a linked client.';
  if (!data.startDate) errors.startDate = 'Start date is required.';
  if (data.budget !== '' && data.budget !== undefined && data.budget !== null && Number(data.budget) < 0) errors.budget = 'Budget cannot be negative.';
  if (data.startDate && data.endDate && new Date(data.endDate) < new Date(data.startDate)) errors.endDate = 'End date must be on or after start date.';
  return errors;
};

function ProjectForm({ initialData, onSubmit, onCancel }) {
  const [formData, setFormData] = useState({
    projectName: '',
    clientId: '',
    startDate: new Date().toISOString().split('T')[0],
    endDate: '',
    status: 'Not Started',
    budget: '',
  });
  const [clients, setClients] = useState([]);
  const [loadingLists, setLoadingLists] = useState(true);
  const [errors, setErrors] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [serverError, setServerError] = useState('');

  useEffect(() => {
    const loadClients = async () => {
      setLoadingLists(true);
      try {
        setClients(await getClients());
      } catch {
        setClients([]);
      } finally {
        setLoadingLists(false);
      }
    };
    loadClients();
  }, []);

  useEffect(() => {
    if (initialData) {
      setFormData({
        projectName: initialData.projectName || '',
        clientId: initialData.clientId || initialData.client?.id || '',
        startDate: initialData.startDate ? initialData.startDate.split('T')[0] : new Date().toISOString().split('T')[0],
        endDate: initialData.endDate ? initialData.endDate.split('T')[0] : '',
        status: initialData.status || 'Not Started',
        budget: initialData.budget || '',
      });
    }
    setErrors({});
    setServerError('');
  }, [initialData]);

  const handleChange = (event) => {
    const { name, value } = event.target;
    setFormData((current) => ({ ...current, [name]: value }));
    if (errors[name]) setErrors((current) => ({ ...current, [name]: '' }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    const validationErrors = validate(formData);
    if (Object.keys(validationErrors).length > 0) {
      setErrors(validationErrors);
      return;
    }
    setSubmitting(true);
    setServerError('');
    try {
      await onSubmit({
        projectName: formData.projectName,
        clientId: formData.clientId,
        studentId: null,
        startDate: formData.startDate,
        endDate: formData.endDate || null,
        status: formData.status,
        budget: formData.budget !== '' ? formData.budget : null,
      });
    } catch (err) {
      setServerError(err.response?.data?.message || 'An error occurred. Please try again.');
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="project-form-fields flex h-full min-w-0 flex-col space-y-4">
      {serverError && <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm font-bold text-rose-800">{serverError}</div>}

      <div className="flex-1 space-y-4">
        <FormInput label="Project Name" name="projectName" value={formData.projectName} onChange={handleChange} required placeholder="e.g. Mobile App Redesign" error={errors.projectName} />

        <div className="project-form-client-panel min-w-0 rounded-2xl border border-sky-100 bg-sky-50/70 p-4">
          <label className="mb-1 block text-xs font-bold uppercase tracking-wide text-slate-600">
            Linked Client <span className="text-rose-500">*</span>
          </label>
          <select
            name="clientId"
            value={formData.clientId}
            onChange={handleChange}
            disabled={loadingLists}
            className="h-11 w-full min-w-0 rounded-xl border border-[var(--border)] bg-white px-3 text-sm font-bold leading-5 text-slate-800 outline-none focus:border-[var(--purple-950)] focus:ring-2 focus:ring-[var(--purple-950)]/20"
          >
            <option value="">{loadingLists ? 'Loading clients...' : 'Choose linked client'}</option>
            {clients.map((client) => (
              <option key={client.id} value={client.id}>
                {client.clientName} {client.company ? `(${client.company})` : ''}
              </option>
            ))}
          </select>
          {errors.clientId && <span className="mt-1 block text-xs font-medium text-rose-600">{errors.clientId}</span>}
          <p className="project-form-helper mt-2 text-[11px] font-semibold text-slate-500">Projects are now linked only with client accounts.</p>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <FormInput label="Start Date" type="date" name="startDate" value={formData.startDate} onChange={handleChange} required error={errors.startDate} />
          <div>
            <FormInput label="End Date (Optional)" type="date" name="endDate" value={formData.endDate} onChange={handleChange} error={errors.endDate} />
            <span className="project-form-helper block text-[11px] font-medium text-slate-400">Leave blank if ongoing</span>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <FormInput
            label="Project Status"
            type="select"
            name="status"
            value={formData.status}
            onChange={handleChange}
            options={[
              { value: 'Not Started', label: 'Not Started' },
              { value: 'In Progress', label: 'In Progress' },
              { value: 'Completed', label: 'Completed' },
              { value: 'Delayed', label: 'Delayed' },
            ]}
          />
          <FormInput label="Budget / Total Amount (Rs.)" type="number" name="budget" value={formData.budget} onChange={handleChange} placeholder="e.g. 150000" error={errors.budget} />
        </div>
      </div>

      <div className="flex justify-end gap-3 border-t border-[var(--border)] pt-4">
        <button type="button" onClick={onCancel} disabled={submitting} className="rounded-xl px-5 py-2.5 font-bold text-slate-600 transition-colors hover:bg-slate-100 disabled:opacity-50">Cancel</button>
        <button type="submit" disabled={submitting} className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-[var(--purple-600)] to-[var(--purple-700)] px-5 py-2.5 font-bold text-white shadow-md shadow-[var(--purple-600)]/20 transition-colors hover:from-[var(--purple-700)] hover:to-[var(--purple-900)] active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-60">
          {submitting ? <><span className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" /> Saving...</> : initialData ? 'Update Project' : 'Create Project'}
        </button>
      </div>
    </form>
  );
}

export default ProjectForm;
