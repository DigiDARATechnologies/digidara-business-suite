import React, { useState, useEffect } from 'react';
import FormInput from '../../../components/common/FormInput';

const DATE_ONLY_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
const isValidDateOnly = (value) => {
  if (!DATE_ONLY_PATTERN.test(value || '')) return false;
  const [year, month, day] = value.split('-').map(Number);
  const date = new Date(Date.UTC(year, month - 1, day));
  return date.getUTCFullYear() === year && date.getUTCMonth() === month - 1 && date.getUTCDate() === day;
};

const validate = (data) => {
  const errors = {};
  if (!data.category?.trim()) errors.category = 'Category is required.';
  if (!data.expenseType) errors.expenseType = 'Expense type is required.';
  if (!data.amount || Number(data.amount) <= 0) errors.amount = 'Amount must be a positive number.';
  if (!isValidDateOnly(data.expenseDate)) errors.expenseDate = 'Enter a valid expense date.';
  if (data.isSubscription && !isValidDateOnly(data.expiryDate)) errors.expiryDate = 'Enter a valid subscription expiry date.';
  return errors;
};

const todayLocalString = () => {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
};

function ExpenseForm({ initialData, onSubmit, onCancel }) {
  const [formData, setFormData] = useState({
    category: '',
    expenseType: 'Indirect',
    amount: '',
    expenseDate: todayLocalString(),
    description: '',
    isSubscription: false,
    expiryDate: '',
  });
  const [errors, setErrors] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [serverError, setServerError] = useState('');

  useEffect(() => {
    if (initialData) {
      setFormData({
        category: initialData.category || '',
        expenseType: initialData.expenseType || 'Indirect',
        amount: initialData.amount || '',
        expenseDate: initialData.expenseDate || todayLocalString(),
        description: initialData.description || '',
        isSubscription: Boolean(initialData.isSubscription),
        expiryDate: initialData.expiryDate || '',
      });
    }
    setErrors({});
    setServerError('');
  }, [initialData]);

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    const val = type === 'checkbox' ? checked : value;
    setFormData((prev) => {
      const next = { ...prev, [name]: val };
      return next;
    });
    if (errors[name]) setErrors((prev) => ({ ...prev, [name]: '' }));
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
      await onSubmit({
        ...formData,
        expiryDate: formData.isSubscription ? formData.expiryDate : null,
      });
    } catch (err) {
      setServerError(err.response?.data?.message || 'An error occurred. Please try again.');
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="flex flex-col h-full space-y-4">
      {serverError && (
        <div className="p-3 bg-rose-50 border border-rose-200 rounded-xl text-rose-800 text-sm font-bold">
          {serverError}
        </div>
      )}

      <div className="space-y-3 flex-1 overflow-y-auto pr-1">
        <FormInput
          label="Category"
          name="category"
          value={formData.category}
          onChange={handleChange}
          required
          placeholder="e.g. AI Tools, Software, Hosting, Tea & Snacks"
          error={errors.category}
        />

        <FormInput
          label="Expense Type"
          type="select"
          name="expenseType"
          value={formData.expenseType}
          onChange={handleChange}
          required
          error={errors.expenseType}
          options={[
            { value: 'Direct', label: 'Direct Expense (Project & Product costs)' },
            { value: 'Indirect', label: 'Indirect Expense (Overhead & Operations)' },
          ]}
        />

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <FormInput
            label="Amount (₹)"
            type="number"
            name="amount"
            value={formData.amount}
            onChange={handleChange}
            required
            error={errors.amount}
          />

          <FormInput
            label="Expense Date"
            type="date"
            name="expenseDate"
            value={formData.expenseDate}
            onChange={handleChange}
            error={errors.expenseDate}
          />
        </div>

        {initialData?.isSubscription && <div className="rounded-xl border border-indigo-200 bg-indigo-50 p-3 text-xs font-semibold text-indigo-800">This is a preserved legacy subscription expense. Manage all new recurring bills in the Subscription Tracker.</div>}

        <FormInput
          label="Description"
          type="textarea"
          name="description"
          value={formData.description}
          onChange={handleChange}
          placeholder="e.g. Monthly Claude API Subscription"
        />
      </div>

      <div className="flex justify-end gap-3 pt-4 border-t border-[var(--border)]">
        <button
          type="button"
          onClick={onCancel}
          disabled={submitting}
          className="px-5 py-2.5 text-slate-600 hover:bg-slate-100 rounded-xl font-bold transition-colors disabled:opacity-50"
        >
          Cancel
        </button>
        <button
          type="submit"
          disabled={submitting}
          className="px-5 py-2.5 bg-rose-600 text-white rounded-xl font-bold shadow-md shadow-rose-600/20 hover:bg-rose-700 transition-colors disabled:opacity-60 disabled:cursor-not-allowed flex items-center gap-2 active:scale-[0.98]"
        >
          {submitting ? (
            <>
              <span className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" /> Saving...
            </>
          ) : (
            'Save Expense'
          )}
        </button>
      </div>
    </form>
  );
}

export default ExpenseForm;
