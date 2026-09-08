import React from 'react';
import { FiChevronDown, FiAlertCircle } from 'react-icons/fi';

function FormInput({ label, type = "text", name, value, onChange, required = false, options = [], error = '', placeholder = '' }) {
  const accessibleLabel = label || name || 'field';
  const baseClass = "w-full px-4 py-3 border rounded-2xl text-sm font-semibold shadow-sm focus:outline-none focus:ring-2 transition-all placeholder-slate-400";
  const normalClass = `${baseClass} border-white/80 bg-white/82 backdrop-blur focus:ring-[var(--purple-500)] focus:border-[var(--purple-500)] text-slate-900`;
  const errorClass  = `${baseClass} border-rose-400 bg-rose-50 focus:ring-rose-400/50 focus:border-rose-500 text-rose-900`;
  const inputClass  = error ? errorClass : normalClass;

  return (
    <div className="mb-5">
      {label && <label htmlFor={name} className="block text-sm font-bold text-slate-700 mb-2">
        {label} {required && <span className="text-rose-500">*</span>}
      </label>}

      {type === "select" ? (
        <div className="relative">
          <select
            name={name}
            value={value}
            onChange={onChange}
            required={required}
            className={`appearance-none ${inputClass} pr-10`}
          >
            <option value="" disabled>Select {accessibleLabel}</option>
            {options.map((opt) => (
              <option key={opt.value} value={opt.value}>{opt.label}</option>
            ))}
          </select>
          <FiChevronDown className={`absolute right-3 top-1/2 -translate-y-1/2 pointer-events-none ${error ? 'text-rose-500' : 'text-slate-400'}`} />
        </div>
      ) : type === "textarea" ? (
        <textarea
          name={name}
          value={value}
          onChange={onChange}
          required={required}
          rows="3"
          className={inputClass}
          placeholder={placeholder || `Enter ${accessibleLabel.toLowerCase()}`}
          aria-label={accessibleLabel}
        />
      ) : (
        <div className="relative">
          <input
            type={type}
            name={name}
            value={value}
            onChange={onChange}
            required={required}
            className={inputClass}
            placeholder={placeholder || `Enter ${accessibleLabel.toLowerCase()}`}
            aria-label={accessibleLabel}
          />
          {error && (
            <FiAlertCircle className="absolute right-3 top-1/2 -translate-y-1/2 text-rose-500 pointer-events-none" />
          )}
        </div>
      )}

      {error && (
        <p className="mt-2 text-xs text-rose-600 font-bold flex items-center gap-1 animate-fade-in">
          {error}
        </p>
      )}
    </div>
  );
}

export default FormInput;
