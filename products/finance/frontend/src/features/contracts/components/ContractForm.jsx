import React, { useEffect, useState } from "react";
import ActionButton from "../../../components/ui/ActionButton";
import { CONTRACT_TYPES, contractTypeFormValues } from "../utils/contractType";
import { getNextContractNumber } from "../services/contractService";

const empty = {
  projectId: "",
  contractNumber: "",
  title: "",
  description: "",
  contractType: "",
  customContractType: "",
  workType: "",
  status: "Draft",
  contractDate: "",
  effectiveDate: "",
  startDate: "",
  endDate: "",
  contractValue: "",
  currency: "INR",
  paymentTerms: "",
  signedDate: "",
  notes: "",
};

const fieldClass = "mt-1 h-10 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-100";
const today = () => new Date().toISOString().slice(0, 10);

export default function ContractForm({
  initialData,
  onSubmit,
  onCancel,
  canSubmit = true,
  submitDisabledMessage = "Complete the required fields before saving.",
  projects = null,
  requireProject = false,
}) {
  const [form, setForm] = useState(empty);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setForm(initialData ? { ...Object.fromEntries(Object.keys(empty).map((key) => [key, initialData[key] ?? empty[key]])), ...contractTypeFormValues(initialData) } : { ...empty, contractDate: today() });
    setError("");
    setSaving(false);
  }, [initialData]);

  useEffect(() => {
    if (initialData) return undefined;
    let active = true;
    getNextContractNumber()
      .then((contractNumber) => { if (active) setForm((current) => ({ ...current, contractNumber: contractNumber || "" })); })
      .catch(() => { if (active) setForm((current) => ({ ...current, contractNumber: "" })); });
    return () => { active = false; };
  }, [initialData]);

  const change = (key, value) => setForm((current) => ({ ...current, [key]: value }));

  const submit = async (event) => {
    event.preventDefault();
    if (!canSubmit) return setError(submitDisabledMessage);
    if (requireProject && !form.projectId) return setError("Project is required.");
    if (!initialData && !form.title.trim()) return setError("Contract title is required.");
    if (initialData && !form.title.trim() && !form.contractNumber.trim()) return setError("Contract title or contract number is required.");
    if (!form.contractType) return setError("Contract Type is required.");
    if (!form.workType.trim()) return setError("Work Type is required.");
    if (!form.contractDate) return setError("Contract Date is required.");

    const customContractType = form.customContractType.trim();
    if (form.contractType === "Other" && !customContractType) return setError("Specify Contract Type is required when Contract Type is Other.");
    if (form.startDate && form.endDate && form.endDate < form.startDate) return setError("End date must be on or after start date.");

    setSaving(true);
    setError("");
    try {
      await onSubmit({
        ...form,
        contractNumber: initialData ? form.contractNumber : null,
        projectId: form.projectId ? Number(form.projectId) : null,
        customContractType: form.contractType === "Other" ? customContractType : null,
        workType: form.workType.trim(),
        contractValue: form.contractValue === "" ? null : Number(form.contractValue),
        contractDate: form.contractDate || null,
        effectiveDate: form.effectiveDate || null,
        startDate: form.startDate || null,
        endDate: form.endDate || null,
        signedDate: form.signedDate || null,
      });
    } catch (err) {
      setError(err.response?.data?.message || err.message || "Unable to save contract.");
      setSaving(false);
    }
    return undefined;
  };

  const input = (label, key, type = "text") => (
    <label className="text-xs font-bold uppercase tracking-wide text-slate-600">
      {label}
      <input className={fieldClass} type={type} value={form[key]} min={type === "number" ? 0 : undefined} step={type === "number" ? "0.01" : undefined} onChange={(event) => change(key, event.target.value)} />
    </label>
  );

  return (
    <form onSubmit={submit} className="space-y-4">
      {error && <p className="rounded-lg bg-rose-50 p-3 text-sm font-semibold text-rose-700">{error}</p>}
      <div className="grid gap-4 sm:grid-cols-2">
        {projects && (
          <label className="text-xs font-bold uppercase tracking-wide text-slate-600 sm:col-span-2">
            Project {requireProject ? "*" : ""}
            <select className={fieldClass} value={form.projectId} required={requireProject} onChange={(event) => change("projectId", event.target.value)}>
              <option value="">Select project</option>
              {projects.map((project) => <option key={project.id} value={project.id}>{project.projectName} - {project.client?.clientName || project.student?.name || "Unlinked"}</option>)}
            </select>
          </label>
        )}

        <label className="text-xs font-bold uppercase tracking-wide text-slate-600">
          Contract number
          <input className={`${fieldClass} bg-violet-50 font-extrabold tracking-wide`} value={form.contractNumber} readOnly placeholder="Generated when saved" />
          <span className="mt-1 block text-[11px] font-semibold normal-case tracking-normal text-slate-400">Automatically generated continuously by the system.</span>
        </label>
        {input("Title", "title")}

        <label className="text-xs font-bold uppercase tracking-wide text-slate-600">
          Contract Type *
          <select className={fieldClass} value={form.contractType} required onChange={(event) => change("contractType", event.target.value)}>
            <option value="">Select Contract Type</option>
            {CONTRACT_TYPES.map((type) => <option key={type} value={type}>{type}</option>)}
          </select>
          {form.contractType === "Other" && (
            <span className="mt-3 block">
              Specify Contract Type *
              <input className={fieldClass} value={form.customContractType} required maxLength={255} placeholder="Enter contract type" onChange={(event) => change("customContractType", event.target.value)} />
            </span>
          )}
        </label>

        <label className="text-xs font-bold uppercase tracking-wide text-slate-600">
          Work Type *
          <select className={fieldClass} value={form.workType} required onChange={(event) => change("workType", event.target.value)}>
            <option value="">Select Work Type</option>
            <option value="Client Project">Client Project</option>
            <option value="Software Development">Software Development</option>
            <option value="AI / Automation">AI / Automation</option>
            <option value="Digital Marketing">Digital Marketing</option>
            <option value="Consulting">Consulting</option>
            <option value="Maintenance / Support">Maintenance / Support</option>
            <option value="Training">Training</option>
            <option value="Other">Other</option>
          </select>
        </label>

        {input("Contract date", "contractDate", "date")}
        {input("Effective date", "effectiveDate", "date")}
        {input("Start date", "startDate", "date")}
        {input("End date", "endDate", "date")}
        {input("Signed date", "signedDate", "date")}
        {input("Contract value", "contractValue", "number")}

        <label className="text-xs font-bold uppercase tracking-wide text-slate-600">
          Currency
          <select className={fieldClass} value={form.currency} onChange={(event) => change("currency", event.target.value)}>
            <option>INR</option>
            <option>USD</option>
          </select>
        </label>
      </div>

      {[["Description", "description"], ["Payment terms", "paymentTerms"], ["Notes", "notes"]].map(([label, key]) => (
        <label key={key} className="block text-xs font-bold uppercase tracking-wide text-slate-600">
          {label}
          <textarea className="mt-1 min-h-20 w-full rounded-lg border border-slate-200 p-3 text-sm outline-none focus:border-violet-400" value={form[key]} onChange={(event) => change(key, event.target.value)} />
        </label>
      ))}

      <div className="flex justify-end gap-2">
        <ActionButton type="button" variant="secondary" onClick={onCancel}>Cancel</ActionButton>
        <ActionButton type="submit" disabled={saving}>{saving ? "Saving..." : initialData ? "Update Contract" : "Add Contract"}</ActionButton>
      </div>
    </form>
  );
}
