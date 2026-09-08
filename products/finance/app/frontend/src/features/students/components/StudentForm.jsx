import React, { useState, useEffect } from 'react';
import FormInput from '../../../components/common/FormInput';

const validate = (data) => {
  const errors = {};
  if (!data.name?.trim()) errors.name = 'Full name is required.';
  if (!data.email?.trim()) {
    errors.email = 'Email is required.';
  } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(data.email)) {
    errors.email = 'Please enter a valid email address.';
  }
  if (data.fees !== '' && data.fees !== undefined && Number(data.fees) < 0) {
    errors.fees = 'Fees cannot be negative.';
  }
  return errors;
};

const emptyStudent = {
  name: '',
  email: '',
  phone: '',
  course: '',
  fees: '',
  status: 'Active',
  feeDueDate: '',
  feeRemindersEnabled: true,
};

const normalizeDateOnly = (value) => String(value || '').slice(0, 10);

const buildStudentPayload = (data) => ({
  name: data.name.trim(),
  email: data.email.trim(),
  phone: data.phone.trim(),
  course: data.course.trim(),
  fees: data.fees === '' ? null : Number(data.fees),
  status: data.status || 'Active',
  feeDueDate: data.feeDueDate || null,
  feeRemindersEnabled: data.feeRemindersEnabled !== false,
});

function StudentForm({ initialData, onSubmit, onCancel }) {
  const [formData, setFormData] = useState(emptyStudent);
  const [errors, setErrors] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [serverError, setServerError] = useState('');

  useEffect(() => {
    if (initialData) {
      setFormData({
        name: initialData.name || '',
        email: initialData.email || '',
        phone: initialData.phone || '',
        course: initialData.course || '',
        fees: initialData.fees ?? '',
        status: initialData.status || 'Active',
        feeDueDate: normalizeDateOnly(initialData.feeDueDate),
        feeRemindersEnabled: initialData.feeRemindersEnabled !== false,
      });
    } else {
      setFormData(emptyStudent);
    }
    setErrors({});
    setServerError('');
  }, [initialData]);

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    setFormData(prev => ({ ...prev, [name]: type === 'checkbox' ? checked : value }));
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
      await onSubmit(buildStudentPayload(formData));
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
        <FormInput label="Full Name" name="name" value={formData.name} onChange={handleChange} required error={errors.name} />
        <FormInput label="Email Address" type="email" name="email" value={formData.email} onChange={handleChange} required error={errors.email} />
        
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <FormInput label="Phone Number" name="phone" value={formData.phone} onChange={handleChange} />
          <FormInput label="Course Enrolled" name="course" value={formData.course} onChange={handleChange} />
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <FormInput label="Fee Due Date" type="date" name="feeDueDate" value={formData.feeDueDate} onChange={handleChange} />
          <label className="flex items-center gap-2 rounded-xl border border-violet-200 bg-violet-50 px-4 text-sm font-bold text-violet-900"><input type="checkbox" name="feeRemindersEnabled" checked={formData.feeRemindersEnabled} onChange={handleChange} /> Payment reminders enabled</label>
        </div>
        
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <FormInput label="Total Fees (₹)" type="number" name="fees" value={formData.fees} onChange={handleChange} error={errors.fees} />
          <FormInput
            label="Enrollment Status" type="select" name="status" value={formData.status} onChange={handleChange}
            options={[{ value: 'Active', label: 'Active' }, { value: 'Inactive', label: 'Inactive' }]}
          />
        </div>
      </div>

      <div className="flex justify-end gap-3 mt-6 pt-6 border-t border-[var(--border)]">
        <button type="button" onClick={onCancel} disabled={submitting} className="px-5 py-2.5 text-slate-600 hover:bg-slate-100 rounded-xl font-bold transition-colors disabled:opacity-50">
          Cancel
        </button>
        <button type="submit" disabled={submitting} className="px-5 py-2.5 bg-gradient-to-r from-[var(--purple-600)] to-[var(--purple-700)] text-white rounded-xl font-bold shadow-md shadow-[var(--purple-600)]/20 hover:from-[var(--purple-700)] hover:to-[var(--purple-900)] transition-colors disabled:opacity-60 disabled:cursor-not-allowed flex items-center gap-2 active:scale-[0.98]">
          {submitting ? <><span className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" /> Saving...</> : 'Save Student'}
        </button>
      </div>
    </form>
  );
}

export default StudentForm;
