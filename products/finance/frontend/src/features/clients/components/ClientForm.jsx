import React, { useState, useEffect } from 'react';
import FormInput from '../../../components/common/FormInput';

const validate = (data) => {
  const errors = {};
  if (!data.clientName?.trim()) errors.clientName = 'Client name is required.';
  if (!data.email?.trim()) {
    errors.email = 'Email is required.';
  } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(data.email)) {
    errors.email = 'Please enter a valid email address.';
  }
  if (data.amount !== '' && data.amount !== undefined && Number(data.amount) < 0) {
    errors.amount = 'Amount cannot be negative.';
  }
  return errors;
};

function ClientForm({ initialData, onSubmit, onCancel }) {
  const [formData, setFormData] = useState({
    clientName: '', company: '', email: '', phone: '', address: '', amount: '', status: 'Active'
  });
  const [errors, setErrors] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [serverError, setServerError] = useState('');

  useEffect(() => {
    if (initialData) {
      setFormData({
        clientName: initialData.clientName || '',
        company: initialData.company || '',
        email: initialData.email || '',
        phone: initialData.phone || '',
        address: initialData.address || '',
        amount: initialData.amount || '',
        status: initialData.status || 'Active',
      });
    }
    setErrors({});
    setServerError('');
  }, [initialData]);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({ ...prev, [name]: value }));
    if (errors[name]) setErrors(prev => ({ ...prev, [name]: '' }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const validationErrors = validate(formData);
    if (Object.keys(validationErrors).length > 0) {
      setErrors(validationErrors);
      return;
    }
    setSubmitting(true);
    setServerError('');
    try {
      await onSubmit(formData);
    } catch (err) {
      setServerError(err.response?.data?.message || 'An error occurred. Please try again.');
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="flex flex-col h-full">
      {serverError && (
        <div className="mb-4 p-3 bg-rose-50 border border-rose-200 rounded-xl text-rose-800 text-sm font-bold">
          {serverError}
        </div>
      )}
      
      <div className="space-y-1 flex-1">
        <FormInput label="Client Name" name="clientName" value={formData.clientName} onChange={handleChange} required error={errors.clientName} />
        <FormInput label="Company Name" name="company" value={formData.company} onChange={handleChange} />
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <FormInput label="Email Address" type="email" name="email" value={formData.email} onChange={handleChange} required error={errors.email} />
          <FormInput label="Phone Number" type="tel" name="phone" value={formData.phone} onChange={handleChange} />
        </div>
        <FormInput label="Billing Address" name="address" value={formData.address} onChange={handleChange} type="textarea" rows={2} />
        
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <FormInput label="Total Project Contract Value (₹)" type="number" name="amount" value={formData.amount} onChange={handleChange} error={errors.amount} placeholder="e.g. 300000 (3 Lakhs)" />
            <p className="text-[11px] font-medium text-slate-500 mt-1">Total agreed contract budget. Update this when new scope/requirements are added.</p>
          </div>
          <FormInput
            label="Client Status" type="select" name="status" value={formData.status} onChange={handleChange}
            options={[{ value: 'Active', label: 'Active' }, { value: 'Inactive', label: 'Inactive' }]}
          />
        </div>
      </div>

      <div className="flex justify-end gap-3 mt-6 pt-6 border-t border-[var(--border)]">
        <button type="button" onClick={onCancel} disabled={submitting} className="px-5 py-2.5 text-slate-600 hover:bg-slate-100 rounded-xl font-bold transition-colors disabled:opacity-50">
          Cancel
        </button>
        <button type="submit" disabled={submitting} className="px-5 py-2.5 bg-gradient-to-r from-[var(--purple-600)] to-[var(--purple-700)] text-white rounded-xl font-bold shadow-md shadow-[var(--purple-600)]/20 hover:from-[var(--purple-700)] hover:to-[var(--purple-900)] transition-colors disabled:opacity-60 disabled:cursor-not-allowed flex items-center gap-2 active:scale-[0.98]">
          {submitting ? <><span className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" /> Saving...</> : 'Save Client'}
        </button>
      </div>
    </form>
  );
}

export default ClientForm;
