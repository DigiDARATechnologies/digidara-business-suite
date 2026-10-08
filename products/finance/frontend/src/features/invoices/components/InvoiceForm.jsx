import React, { useState, useEffect, useMemo, useRef } from 'react';
import {
  FiFileText, FiUser, FiPackage, FiAlignLeft, FiPlus, FiTrash2,
  FiChevronDown, FiAlertCircle, FiLoader
} from 'react-icons/fi';
import { getNextInvoiceNumber } from '../services/invoiceService';
import { getClients } from '../../clients/services/clientService';
import { getStudents } from '../../students/services/studentService';
import { useAuth } from '../../../context/AuthContext';

const getInvoiceCategories = (prefix = 'DD') => [
  { value: 'BB', label: 'Business to Business (BB)', sample: `${prefix}/BB/26-27/0001` },
  { value: 'BC', label: 'Business to Consumer (BC)', sample: `${prefix}/BC/26-27/0001` },
  { value: 'BE', label: 'Business to Export (BE)', sample: `${prefix}/BE/26-27/0001` },
];

const allowedInvoiceCategories = ['BB', 'BC', 'BE'];

// ─── Section Tab ─────────────────────────────────────────────────────────────
const SectionHeader = ({ icon: Icon, title, description }) => (
  <div className="flex items-center gap-3 border-b border-[var(--border)] pb-3">
    <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-[var(--purple-100)] text-[var(--purple-700)] ring-1 ring-[var(--purple-100)]">
      <Icon size={18} />
    </span>
    <div>
      <h3 className="text-base font-black text-slate-950">{title}</h3>
      <p className="text-xs font-medium text-slate-500">{description}</p>
    </div>
  </div>
);

// ─── Field ────────────────────────────────────────────────────────────────────
const Field = ({ label, error, children, required }) => (
  <div className="flex flex-col gap-1">
    <label className="text-xs font-bold text-slate-600 uppercase tracking-wide">
      {label}{required && <span className="text-rose-500 ml-0.5">*</span>}
    </label>
    {children}
    {error && (
      <span className="flex items-center gap-1 text-xs text-rose-600 font-medium">
        <FiAlertCircle size={11} /> {error}
      </span>
    )}
  </div>
);

// ─── Input component ──────────────────────────────────────────────────────────
const Input = ({ className = '', ...props }) => (
  <input
    className={`h-10 px-3 bg-white border border-[var(--border)] rounded-lg text-sm font-medium text-slate-800
      focus:outline-none focus:ring-2 focus:ring-[var(--purple-950)]/20 focus:border-[var(--purple-950)] transition-all
      placeholder-slate-300 disabled:bg-[var(--purple-50)] disabled:text-slate-400 ${className}`}
    {...props}
  />
);

// ─── Select component ─────────────────────────────────────────────────────────
const Select = ({ children, className = '', ...props }) => (
  <div className="relative">
    <select
      className={`h-10 w-full px-3 pr-8 bg-white border border-[var(--border)] rounded-lg text-sm font-medium
        text-slate-800 focus:outline-none focus:ring-2 focus:ring-[var(--purple-950)]/20 focus:border-[var(--purple-950)]
        transition-all appearance-none cursor-pointer ${className}`}
      {...props}
    >
      {children}
    </select>
    <FiChevronDown size={14} className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 pointer-events-none" />
  </div>
);

const SearchableSelect = ({ options, value, onChange, placeholder, searchPlaceholder, getLabel, getSearchText }) => {
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState('');
  const rootRef = useRef(null);
  const selected = options.find((option) => String(option.id) === String(value));
  const term = search.trim().toLowerCase();
  const matches = term ? options.filter((option) => getSearchText(option).toLowerCase().includes(term)) : options;

  useEffect(() => {
    const close = (event) => {
      if (!rootRef.current?.contains(event.target)) setOpen(false);
    };
    document.addEventListener('mousedown', close);
    return () => document.removeEventListener('mousedown', close);
  }, []);

  return (
    <div ref={rootRef} className="relative">
      <button type="button" onClick={() => { setOpen((current) => !current); setSearch(''); }} className="flex h-10 w-full items-center justify-between rounded-lg border border-[var(--border)] bg-white px-3 text-left text-sm font-medium text-slate-800 transition-all focus:border-[var(--purple-950)] focus:outline-none focus:ring-2 focus:ring-[var(--purple-950)]/20">
        <span className={selected ? '' : 'text-slate-400'}>{selected ? getLabel(selected) : placeholder}</span>
        <FiChevronDown size={14} className={`shrink-0 text-slate-400 transition-transform ${open ? 'rotate-180' : ''}`} />
      </button>
      {open && (
        <div className="absolute z-40 mt-1 w-full overflow-hidden rounded-xl border border-violet-200 bg-white shadow-xl">
          <div className="border-b border-slate-100 p-2">
            <input autoFocus type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder={searchPlaceholder} className="h-9 w-full rounded-lg border border-slate-200 px-3 text-sm outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-100" />
          </div>
          <div className="max-h-56 overflow-y-auto p-1">
            {matches.map((option) => (
              <button key={option.id} type="button" onClick={() => { onChange(option); setOpen(false); setSearch(''); }} className={`block w-full rounded-lg px-3 py-2 text-left text-sm font-semibold hover:bg-violet-50 ${String(option.id) === String(value) ? 'bg-violet-100 text-violet-800' : 'text-slate-700'}`}>
                {getLabel(option)}
              </button>
            ))}
            {!matches.length && <p className="px-3 py-4 text-center text-sm text-slate-500">No matching person found</p>}
          </div>
        </div>
      )}
    </div>
  );
};

// ─── Totals Row ───────────────────────────────────────────────────────────────
const TotalRow = ({ label, value, bold, accent, border }) => (
  <div className={`flex justify-between items-center py-1.5 ${border ? 'border-t border-[var(--border)] mt-1 pt-2.5' : ''}`}>
    <span className={`text-sm ${bold ? 'font-bold text-slate-800' : 'text-slate-500'}`}>{label}</span>
    <span className={`text-sm tabular-nums ${bold ? 'font-extrabold' : 'font-semibold'} ${accent ? 'text-[var(--purple-950)]' : 'text-slate-700'}`}>
      {value}
    </span>
  </div>
);

// ─── Default item ─────────────────────────────────────────────────────────────
let nextLocalItemId = 0;
const newItem = () => ({ id: `new-${Date.now()}-${nextLocalItemId += 1}`, description: '', qty: 1, unitPrice: '', tax: 18, discount: 0 });

// ─── Validation ───────────────────────────────────────────────────────────────
const validate = (data, studentsModuleEnabled) => {
  const err = {};
  if (!data.recipientType) err.recipientType = 'Recipient type is required.';
  if (data.recipientType === 'client' && !data.clientId) err.clientId = 'Select customer is required.';
  if (studentsModuleEnabled && data.recipientType === 'student' && !data.studentId) err.studentId = 'Select student is required.';
  if (!data.invoiceNumber?.trim()) err.invoiceNumber = 'Invoice number is required.';
  if (!data.issueDate) err.issueDate = 'Issue date is required.';
  if (data.issueDate && data.dueDate && new Date(data.dueDate) < new Date(data.issueDate))
    err.dueDate = 'Due date must be on or after issue date.';
  if (!data.clientName?.trim()) err.clientName = 'Bill to name is required.';
  if (!data.clientEmail?.trim()) err.clientEmail = 'Recipient email is required.';
  data.items.forEach((item, i) => {
    if (!item.description?.trim()) err[`item_${i}_desc`] = 'Required.';
    if (!item.unitPrice || Number(item.unitPrice) <= 0) err[`item_${i}_price`] = 'Required.';
  });
  return err;
};

// ─── MAIN COMPONENT ───────────────────────────────────────────────────────────
function InvoiceForm({ initialData, prefillData, onSubmit, onCancel }) {
  const { user } = useAuth();
  const studentsModuleEnabled = user?.studentsModuleEnabled === true;
  const section = 0;
  const sections = [];
  const setSection = () => {};
  const [submitting, setSubmitting] = useState(false);
  const [serverError, setServerError] = useState('');
  const [errors, setErrors] = useState({});
  const [clients, setClients] = useState([]);
  const [students, setStudents] = useState([]);
  const [tenantPrefix, setTenantPrefix] = useState('DD');
  
  const [formData, setFormData] = useState({
    invoiceCategory: 'BC',
    clientId: '',
    studentId: '',
    recipientType: 'client',
    invoiceNumber: '',
    issueDate: new Date().toISOString().split('T')[0],
    dueDate: '',
    paymentStatus: 'Unpaid',
    invoiceStatus: 'Sent',
    currency: 'INR',
    paymentMethod: 'Bank Transfer',
    notes: '',
    terms: 'Payment is due within 30 days. Late payments attract 1.5% interest per month.',
    clientName: '',
    clientEmail: '',
    clientPhone: '',
    clientCompany: '',
    clientGST: '',
    clientAddress: '',
    gstType: 'IGST', // IGST or CGST+SGST
    items: [newItem()],
  });

  useEffect(() => {
    if (initialData) {
      setFormData(prev => ({
        ...prev,
        invoiceCategory: allowedInvoiceCategories.includes(initialData.invoiceCategory) ? initialData.invoiceCategory : 'BC',
        clientId: initialData.clientId || '',
        studentId: studentsModuleEnabled ? initialData.studentId || '' : '',
        recipientType: studentsModuleEnabled && initialData.studentId ? 'student' : 'client',
        invoiceNumber: initialData.invoiceNumber || '',
        issueDate: initialData.issueDate ? initialData.issueDate.split('T')[0] : prev.issueDate,
        dueDate: initialData.dueDate ? initialData.dueDate.split('T')[0] : '',
        paymentStatus: initialData.paymentStatus || 'Unpaid',
        invoiceStatus: initialData.invoiceStatus || 'Sent',
        currency: initialData.currency || 'INR',
        notes: initialData.notes || '',
        terms: initialData.terms || prev.terms,
        paymentMethod: initialData.paymentMethod || 'Bank Transfer',
        gstType: initialData.gstType || 'IGST',
        clientEmail: initialData.clientEmail || '',
        clientPhone: initialData.clientPhone || '',
        clientCompany: initialData.clientCompany || '',
        clientGST: initialData.clientGST || '',
        clientAddress: initialData.clientAddress || '',
        clientName: initialData.clientName || '',
        items: initialData.items?.map((item) => ({
          ...newItem(), ...item,
          qty: item.qty ?? item.quantity ?? 1,
          tax: item.tax ?? item.taxRate ?? 0,
          discount: item.discount ?? item.discountRate ?? 0,
        })) || [{
          ...newItem(),
          description: initialData.description || '',
          unitPrice: initialData.amount || '',
          tax: 0,
        }],
      }));
    } else if (prefillData) {
      setFormData(prev => ({
        ...prev,
        invoiceCategory: allowedInvoiceCategories.includes(prefillData.invoiceCategory) ? prefillData.invoiceCategory : prev.invoiceCategory,
        clientId: prefillData.clientId || '',
        studentId: studentsModuleEnabled ? prefillData.studentId || '' : '',
        recipientType: studentsModuleEnabled && prefillData.studentId ? 'student' : 'client',
        paymentStatus: 'Unpaid',
        invoiceStatus: 'Sent',
        clientEmail: prefillData.clientEmail || '',
        clientPhone: prefillData.clientPhone || '',
        clientCompany: prefillData.clientCompany || '',
        clientGST: prefillData.clientGST || '',
        clientAddress: prefillData.clientAddress || '',
        clientName: prefillData.clientName || '',
      }));
    }
    setErrors({});
    setServerError('');
  }, [initialData, prefillData, studentsModuleEnabled]);

  useEffect(() => {
    getClients().then(setClients).catch(() => setClients([]));
    if (studentsModuleEnabled) getStudents().then((records) => setStudents(records.filter((student) => String(student.status || '').toLowerCase() === 'active'))).catch(() => setStudents([]));
    else setStudents([]);
    import('../../settings/services/settingsService').then(({ getInvoiceSettings }) => {
      getInvoiceSettings().then((settings) => {
        if (settings?.prefix) setTenantPrefix(settings.prefix);
        if (!initialData && settings) {
          setFormData(prev => ({
            ...prev,
            currency: settings.currency || prev.currency,
            terms: settings.footerNotes || prev.terms,
          }));
        }
      }).catch(() => {});
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [studentsModuleEnabled]);

  useEffect(() => {
    if (initialData) return;

    let active = true;

    const loadInvoiceNumber = async () => {
      try {
        const data = await getNextInvoiceNumber({
          category: formData.invoiceCategory,
          issueDate: formData.issueDate,
        });
        if (!active) return;
        setFormData(prev => ({ ...prev, invoiceNumber: data.invoiceNumber || '' }));
        setErrors(prev => ({ ...prev, invoiceNumber: '' }));
      } catch {
        if (!active) return;
        setFormData(prev => ({ ...prev, invoiceNumber: '' }));
      }
    };

    loadInvoiceNumber();

    return () => {
      active = false;
    };
  }, [formData.invoiceCategory, formData.issueDate, initialData]);

  // ── Live Calculations ────────────────────────────────────────────────────
  const calc = useMemo(() => {
    const itemTotals = formData.items.map(item => {
      const qty = Number(item.qty) || 0;
      const up  = Number(item.unitPrice) || 0;
      const disc = Number(item.discount) || 0;
      const tax  = Number(item.tax) || 0;
      const subtotal = qty * up;
      const discAmt  = subtotal * (disc / 100);
      const taxable  = subtotal - discAmt;
      const taxAmt   = taxable * (tax / 100);
      return { subtotal, discAmt, taxable, taxAmt, total: taxable + taxAmt };
    });

    const subtotal   = itemTotals.reduce((s, i) => s + i.subtotal, 0);
    const totalDisc  = itemTotals.reduce((s, i) => s + i.discAmt, 0);
    const taxable    = itemTotals.reduce((s, i) => s + i.taxable, 0);
    const totalTax   = itemTotals.reduce((s, i) => s + i.taxAmt, 0);
    const grand      = itemTotals.reduce((s, i) => s + i.total, 0);
    const rounded    = Math.round(grand);
    const roundOff   = rounded - grand;

    return { subtotal, totalDisc, taxable, totalTax, grand, rounded, roundOff, itemTotals };
  }, [formData.items]);

  const selectedClientObj = useMemo(() => {
    return clients.find((c) => String(c.id) === String(formData.clientId));
  }, [clients, formData.clientId]);

  const selectedStudentObj = useMemo(() => {
    return students.find((student) => String(student.id) === String(formData.studentId));
  }, [students, formData.studentId]);


  const fmtINR = (v) => new Intl.NumberFormat('en-IN', { style: 'currency', currency: formData.currency, minimumFractionDigits: 2 }).format(Number(v) || 0);

  // ── Field handlers ───────────────────────────────────────────────────────
  const setField = (key, val) => {
    setFormData(p => ({ ...p, [key]: val }));
    if (errors[key]) setErrors(p => ({ ...p, [key]: '' }));
  };

  const updateItem = (idx, key, val) => {
    const items = [...formData.items];
    items[idx] = { ...items[idx], [key]: val };
    setFormData(p => ({ ...p, items }));
    if (errors[`item_${idx}_${key === 'description' ? 'desc' : 'price'}`])
      setErrors(p => ({ ...p, [`item_${idx}_desc`]: '', [`item_${idx}_price`]: '' }));
  };

  const addItem = () => setFormData(p => ({ ...p, items: [...p.items, newItem()] }));
  const removeItem = (idx) => {
    if (formData.items.length === 1) return;
    setFormData(p => ({ ...p, items: p.items.filter((_, i) => i !== idx) }));
  };

  // ── Submit ───────────────────────────────────────────────────────────────
  const handleSubmit = async (e) => {
    e.preventDefault();
    const errs = validate(formData, studentsModuleEnabled);
    if (Object.keys(errs).length > 0) {
      setErrors(errs);
      return;
    }
    setSubmitting(true);
    setServerError('');
    try {
      // Build payload compatible with backend schema
      const payload = {
        invoiceCategory: formData.invoiceCategory,
        clientId: formData.clientId || null,
        studentId: studentsModuleEnabled ? formData.studentId || null : null,
        invoiceNumber: formData.invoiceNumber,
        issueDate: formData.issueDate,
        dueDate: formData.dueDate ? formData.dueDate : null,
        currency: formData.currency,
        amount: calc.grand,
        clientName: formData.clientName,
        clientEmail: formData.clientEmail,
        clientPhone: formData.clientPhone,
        clientCompany: formData.clientCompany,
        clientGST: formData.clientGST,
        clientAddress: formData.clientAddress,
        paymentMethod: formData.paymentMethod,
        gstType: formData.gstType,
        notes: formData.notes,
        terms: formData.terms,
        items: formData.items,
      };
      await onSubmit(payload);
    } catch (err) {
      setServerError(err.response?.data?.message || 'An error occurred. Please try again.');
      setSubmitting(false);
    }
  };

  const inputCls = 'h-10 px-3 bg-white border border-[var(--border)] rounded-lg text-sm font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-[var(--purple-950)]/20 focus:border-[var(--purple-950)] transition-all placeholder-slate-300';

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-5" style={{ minHeight: 420 }}>

      {/* Server Error */}
      {serverError && (
        <div className="mb-3 px-4 py-3 bg-rose-50 border border-rose-200 rounded-xl text-rose-800 text-sm font-semibold flex items-center gap-2">
          <FiAlertCircle size={16} className="shrink-0" /> {serverError}
        </div>
      )}

      {/* ── SECTION 0: Invoice Details ─────────────────────────────── */}
      <section className="space-y-4 rounded-2xl border border-[var(--border)] bg-white p-4">
        <SectionHeader icon={FiFileText} title="Invoice Details" description="Choose category, dates, lifecycle status, and tax type." />
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <Field label="Recipient Type" required error={errors.recipientType}>
            <Select value={formData.recipientType} onChange={e => {
              const recipientType = e.target.value;
              setFormData((current) => ({ ...current, recipientType, invoiceCategory: recipientType === 'student' ? 'BC' : allowedInvoiceCategories.includes(current.invoiceCategory) ? current.invoiceCategory : 'BC', clientId: '', studentId: '', clientName: '', clientEmail: '', clientPhone: '', clientCompany: '', clientGST: '', clientAddress: '' }));
            }}>
              <option value="client">Customer</option>
              {studentsModuleEnabled && <option value="student">Student</option>}
            </Select>
          </Field>

          {formData.recipientType === 'client' && <Field label="Select Customer" required error={errors.clientId}>
            <SearchableSelect options={clients} value={formData.clientId} placeholder="Select a customer" searchPlaceholder="Search name, company, email, or phone" getLabel={(client) => `${client.clientName}${client.company ? ` · ${client.company}` : ''}`} getSearchText={(client) => [client.clientName, client.company, client.email, client.phone].join(' ')} onChange={(client) => {
              setFormData((current) => ({ ...current, clientId: client.id, studentId: '', clientName: client.clientName || '', clientEmail: client.email || '', clientPhone: client.phone || '', clientCompany: client.company || '', clientAddress: client.address || current.clientAddress || '', clientGST: client.gstNumber || client.gst || current.clientGST || '' }));
              setErrors((current) => ({ ...current, clientId: '', clientName: '', clientEmail: '', clientPhone: '', clientCompany: '', clientAddress: '' }));
            }} />
          </Field>}

          {studentsModuleEnabled && formData.recipientType === 'student' && <Field label="Select Student" required error={errors.studentId}>
            <SearchableSelect options={students} value={formData.studentId} placeholder="Select a student" searchPlaceholder="Search name, course, email, or phone" getLabel={(student) => `${student.name}${student.course ? ` · ${student.course}` : ''}`} getSearchText={(student) => [student.name, student.course, student.email, student.phone].join(' ')} onChange={(student) => {
              setFormData((current) => ({ ...current, studentId: student.id, clientId: '', clientName: student.name || '', clientEmail: student.email || '', clientPhone: student.phone || '', clientCompany: student.course || '', clientGST: '', clientAddress: student.address || '' }));
              setErrors((current) => ({ ...current, studentId: '', clientName: '', clientEmail: '', clientPhone: '', clientCompany: '', clientAddress: '' }));
            }} />
          </Field>}

          {selectedClientObj && (
            <div className="col-span-1 sm:col-span-2 rounded-xl bg-purple-50 p-3 border border-purple-200 flex flex-wrap items-center justify-between gap-2 text-xs text-purple-900 font-semibold">
              <span>Contract Budget: <strong className="text-slate-900 font-extrabold">{fmtINR(selectedClientObj.amount || 0)}</strong></span>
              <span>Billed So Far: <strong className="text-slate-900 font-extrabold">{fmtINR(selectedClientObj.finance?.billedAmount || 0)}</strong></span>
              <span>Unbilled Balance: <strong className="text-purple-700 font-black">{fmtINR(Math.max(0, (Number(selectedClientObj.amount || 0) - Number(selectedClientObj.finance?.billedAmount || 0))))}</strong></span>
            </div>
          )}
          {studentsModuleEnabled && selectedStudentObj && (
            <div className="col-span-1 sm:col-span-2 rounded-xl bg-purple-50 p-3 border border-purple-200 flex flex-wrap items-center justify-between gap-2 text-xs text-purple-900 font-semibold">
              <span>Total Course Fee: <strong className="text-slate-900 font-extrabold">{fmtINR(selectedStudentObj.totalFee ?? selectedStudentObj.fees ?? 0)}</strong></span>
              <span>Paid So Far: <strong className="text-slate-900 font-extrabold">{fmtINR(selectedStudentObj.paidAmount || 0)}</strong></span>
              <span>Remaining Balance: <strong className="text-purple-700 font-black">{fmtINR(selectedStudentObj.outstandingBalance ?? Math.max(0, Number(selectedStudentObj.fees || 0) - Number(selectedStudentObj.paidAmount || 0)))}</strong></span>
            </div>
          )}
          <Field label="Invoice Category" required>
            <Select
              value={formData.invoiceCategory}
              onChange={e => setField('invoiceCategory', e.target.value)}
            >
              {getInvoiceCategories(tenantPrefix).map((category) => (
                <option key={category.value} value={category.value}>{category.label} - {category.sample}</option>
              ))}
            </Select>
          </Field>

          <Field label="Invoice Number" required error={errors.invoiceNumber}>
            <Input
              name="invoiceNumber" value={formData.invoiceNumber} required
              placeholder={getInvoiceCategories(tenantPrefix).find((category) => category.value === formData.invoiceCategory)?.sample || `${tenantPrefix}/BC/26-27/0001`}
              onChange={e => setField('invoiceNumber', e.target.value.toUpperCase())}
              className="bg-[var(--purple-50)] font-extrabold tracking-wide"
            />
            <span className="text-[11px] font-semibold text-slate-400">Auto-filled for the selected category and financial year; editable before saving.</span>
          </Field>

          <Field label="Payment Status">
            <div className="flex h-10 items-center rounded-lg border border-amber-200 bg-amber-50 px-3 text-sm font-extrabold text-amber-700">
              {formData.paymentStatus || 'Unpaid'}
            </div>
            <span className="text-[11px] font-semibold text-slate-400">Calculated from invoice due date and recorded payments.</span>
          </Field>

          <Field label="Invoice Status">
            <div className="flex h-10 items-center rounded-lg border border-sky-200 bg-sky-50 px-3 text-sm font-extrabold text-sky-700">
              {formData.invoiceStatus || 'Sent'}
            </div>
            <span className="text-[11px] font-semibold text-slate-400">Controlled by invoice generation and system actions.</span>
          </Field>

          <Field label="Currency">
            <Select value={formData.currency} onChange={e => setField('currency', e.target.value)}>
              {['INR', 'USD'].map(code => <option key={code} value={code}>{code}</option>)}
            </Select>
          </Field>

          <Field label="Issue Date" required error={errors.issueDate}>
            <Input type="date" value={formData.issueDate} onChange={e => setField('issueDate', e.target.value)} />
          </Field>

          <Field label="Due Date" error={errors.dueDate}>
            <Input type="date" value={formData.dueDate} onChange={e => setField('dueDate', e.target.value)} />
          </Field>

          <Field label="Payment Method">
            <Select value={formData.paymentMethod} onChange={e => setField('paymentMethod', e.target.value)}>
              {['Bank Transfer', 'Cash', 'UPI', 'Cheque', 'Credit Card', 'Online'].map(m => (
                <option key={m}>{m}</option>
              ))}
            </Select>
          </Field>

          <Field label="GST Type">
            <Select value={formData.gstType} onChange={e => setField('gstType', e.target.value)}>
              <option value="IGST">IGST (Inter-State)</option>
              <option value="CGST_SGST">CGST + SGST (Intra-State)</option>
            </Select>
          </Field>
        </div>
      </section>

      {/* ── SECTION 1: Recipient Details ───────────────────────────── */}
      <section className="space-y-4 rounded-2xl border border-[var(--border)] bg-white p-4">
        <SectionHeader icon={FiUser} title="Bill To Details" description="Confirm the customer or student billing information." />
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <Field label="Bill To Name" required error={errors.clientName}>
            <Input value={formData.clientName} placeholder="John Doe" onChange={e => setField('clientName', e.target.value)} />
          </Field>
          <Field label="Recipient Email" required error={errors.clientEmail}>
            <Input type="email" value={formData.clientEmail} placeholder="john@company.com" onChange={e => setField('clientEmail', e.target.value)} />
          </Field>
          <Field label="Phone Number" error={errors.clientPhone}>
            <Input value={formData.clientPhone} placeholder="+91 98765 43210" onChange={e => setField('clientPhone', e.target.value)} />
          </Field>
          <Field label="Company / Course" error={errors.clientCompany}>
            <Input value={formData.clientCompany} placeholder="Acme Corp Pvt. Ltd." onChange={e => setField('clientCompany', e.target.value)} />
          </Field>
          <Field label="GSTIN Number">
            <Input value={formData.clientGST} placeholder="29AABCU9603R1ZX" onChange={e => setField('clientGST', e.target.value)} />
          </Field>
          <Field label="Billing Address" error={errors.clientAddress}>
            <Input value={formData.clientAddress} placeholder="123, MG Road, Bengaluru" onChange={e => setField('clientAddress', e.target.value)} />
          </Field>
        </div>
      </section>

      {/* ── SECTION 2: Items ──────────────────────────────────────────── */}
      <section className="space-y-4 rounded-2xl border border-[var(--border)] bg-white p-4">
        <SectionHeader icon={FiPackage} title="Items and Amount" description="Edit quantity, unit price, tax, discount, and final invoice amount." />
        <div className="flex flex-col gap-4">
          {/* Items Header */}
          <div className="hidden sm:grid grid-cols-[2fr_60px_90px_60px_60px_40px] gap-2">
            {['Description', 'Qty', `Unit Price (${formData.currency})`, 'Tax %', 'Disc %', ''].map(h => (
              <span key={h} className="text-[10px] font-bold text-slate-400 uppercase tracking-wider px-1">{h}</span>
            ))}
          </div>

          {/* Item Rows */}
          <div className="flex flex-col gap-2">
            {formData.items.map((item, idx) => (
              <div key={item.id} className="grid grid-cols-1 sm:grid-cols-[2fr_60px_90px_60px_60px_40px] gap-2 p-3 bg-[var(--purple-50)] rounded-xl border border-[var(--border)]">
                <Field error={errors[`item_${idx}_desc`]}>
                  <Input
                    value={item.description}
                    placeholder="Service or product description"
                    className="w-full"
                    onChange={e => updateItem(idx, 'description', e.target.value)}
                  />
                </Field>
                                <Field label="Qty">
                  <Input
                    type="number"
                    value={item.qty}
                    min="1"
                    className="w-full text-center"
                    onChange={e => updateItem(idx, 'qty', e.target.value)}
                  />
                </Field>
                <Field label="Unit Price">
                  <Input type="number" value={item.unitPrice} placeholder="0.00" className="w-full text-right" onChange={e => updateItem(idx, 'unitPrice', e.target.value)} />
                </Field>
                <Field label="Tax %">
                  <Input type="number" value={item.tax} min="0" max="100" className="w-full text-center" onChange={e => updateItem(idx, 'tax', e.target.value)} />
                </Field>
                <Field label="Discount %">
                  <Input type="number" value={item.discount} min="0" max="100" className="w-full text-center" onChange={e => updateItem(idx, 'discount', e.target.value)} />
                </Field>


                <div className="flex items-start pt-1">
                  <button type="button" onClick={() => removeItem(idx)}
                    className="p-2 rounded-lg text-slate-300 hover:text-rose-500 hover:bg-rose-50 transition-colors disabled:opacity-30"
                    disabled={formData.items.length === 1}>
                    <FiTrash2 size={15} />
                  </button>
                </div>
              </div>
            ))}
          </div>

          <button type="button" onClick={addItem}
            className="flex items-center gap-2 px-4 py-2 text-sm font-semibold text-[var(--purple-950)] border border-dashed border-[var(--purple-950)]/40 rounded-xl hover:bg-[var(--purple-950)]/5 transition-all w-fit">
            <FiPlus size={15} /> Add Line Item
          </button>

          {/* Live Totals */}
          <div className="mt-2 p-4 bg-[var(--purple-50)] rounded-xl border border-[var(--border)]">
            <TotalRow label="Subtotal" value={fmtINR(calc.subtotal)} />
            {calc.totalDisc > 0 && <TotalRow label="Total Discount" value={`- ${fmtINR(calc.totalDisc)}`} />}
            <TotalRow label="Taxable Amount" value={fmtINR(calc.taxable)} />
            {formData.gstType === 'IGST'
              ? <TotalRow label="IGST" value={fmtINR(calc.totalTax)} />
              : <>
                  <TotalRow label="CGST (9%)" value={fmtINR(calc.totalTax / 2)} />
                  <TotalRow label="SGST (9%)" value={fmtINR(calc.totalTax / 2)} />
                </>
            }
            <TotalRow label="Grand Total" value={fmtINR(calc.grand)} bold accent border />
          </div>
        </div>
      </section>

      {/* ── SECTION 3: Notes & Terms ──────────────────────────────────── */}
      <section className="space-y-4 rounded-2xl border border-[var(--border)] bg-white p-4">
        <SectionHeader icon={FiAlignLeft} title="Notes and Summary" description="Add invoice notes and review the final amount before saving." />
        <div className="flex flex-col gap-4">
          <Field label="Notes (visible on invoice)">
            <textarea
              rows={4} value={formData.notes} placeholder="Any additional notes for the client..."
              onChange={e => setField('notes', e.target.value)}
              className="px-3 py-2.5 bg-white border border-[var(--border)] rounded-lg text-sm font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-[var(--purple-950)]/20 focus:border-[var(--purple-950)] transition-all placeholder-slate-300 resize-none"
            />
          </Field>
          <Field label="Terms & Conditions">
            <textarea
              rows={4} value={formData.terms}
              onChange={e => setField('terms', e.target.value)}
              className="px-3 py-2.5 bg-white border border-[var(--border)] rounded-lg text-sm font-medium text-slate-800 focus:outline-none focus:ring-2 focus:ring-[var(--purple-950)]/20 focus:border-[var(--purple-950)] transition-all resize-none"
            />
          </Field>

          {/* Summary panel */}
          <div className="p-4 bg-[var(--purple-950)]/5 border border-[var(--purple-950)]/10 rounded-xl">
            <p className="text-xs font-bold text-[var(--purple-950)] uppercase tracking-wider mb-3">Invoice Summary</p>
            <div className="grid grid-cols-2 gap-2 text-sm">
              <span className="text-slate-500">Invoice #</span><span className="font-bold text-slate-800">{formData.invoiceNumber || '—'}</span>
              <span className="text-slate-500">Recipient</span><span className="font-bold text-slate-800">{formData.clientName || '—'}</span>
              <span className="text-slate-500">Issue Date</span><span className="font-bold text-slate-800">{formData.issueDate || '—'}</span>
              <span className="text-slate-500">Due Date</span><span className="font-bold text-slate-800">{formData.dueDate || '—'}</span>
              <span className="text-slate-500">Items</span><span className="font-bold text-slate-800">{formData.items.length}</span>
              <span className="text-slate-500 font-bold">Grand Total</span>
              <span className="font-extrabold text-[var(--purple-950)] text-base">{fmtINR(calc.grand)}</span>
            </div>
          </div>
        </div>
      </section>

      {/* ── Footer Actions ─────────────────────────────────────────────── */}
      <div className="flex items-center justify-end gap-3 pt-5 border-t border-[var(--border)]">
        <div className="flex gap-2">
          {section > 0 && (
            <button type="button" onClick={() => setSection(s => s - 1)}
              className="px-4 py-2 text-sm font-semibold text-slate-600 border border-[var(--border)] rounded-xl hover:bg-[var(--purple-100)] transition-colors">
              ← Back
            </button>
          )}
        </div>
        <div className="flex gap-2">
          <button type="button" onClick={onCancel} disabled={submitting}
            className="px-4 py-2 text-sm font-semibold text-slate-600 hover:bg-slate-100 rounded-xl transition-colors disabled:opacity-50">
            Cancel
          </button>
          {section < sections.length - 1 ? (
            <button type="button" onClick={() => setSection(s => s + 1)}
              className="px-5 py-2 text-sm font-bold bg-[var(--purple-950)] text-white rounded-xl hover:bg-[var(--purple-950)] transition-colors shadow-md shadow-[var(--purple-950)]/20">
              Next →
            </button>
          ) : (
            <button type="submit" disabled={submitting}
              className="px-6 py-2 text-sm font-bold bg-[var(--purple-950)] text-white rounded-xl hover:bg-[var(--purple-950)] transition-all shadow-md shadow-[var(--purple-950)]/20 disabled:opacity-60 flex items-center gap-2 active:scale-[0.98]">
              {submitting
                ? <><FiLoader size={14} className="animate-spin" /> Saving...</>
                : initialData ? 'Update Invoice' : 'Create Invoice'
              }
            </button>
          )}
        </div>
      </div>
    </form>
  );
}

export default InvoiceForm;
