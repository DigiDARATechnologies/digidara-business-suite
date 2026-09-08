import React, { useCallback, useEffect, useState } from "react";
import { FiAlertTriangle, FiCheck, FiEye, FiFile, FiRefreshCw, FiUpload, FiX, FiZap } from "react-icons/fi";
import Modal from "../../../components/ui/Modal";
import ActionButton from "../../../components/ui/ActionButton";
import {
  approveExpenseExtraction,
  getExpenseDocumentBlob,
  getExpenseExtractions,
  rejectExpenseExtraction,
  reprocessExpenseExtraction,
  updateExpenseExtraction,
  uploadExpenseDocument,
} from "../services/expenseExtractionService";
import { useToast } from "../../../context/ToastContext";

const categories = ["Tea & Snacks", "Software", "Travel", "Office", "Utilities", "Marketing", "Professional Services", "Salary", "Equipment", "Hosting", "Other"];
const editable = [["vendorName", "Vendor", "text"], ["documentNumber", "Invoice / receipt number", "text"], ["documentDate", "Expense Date", "date"], ["dueDate", "Due date", "date"], ["currency", "Currency", "select"], ["subtotal", "Subtotal", "number"], ["taxAmount", "Tax", "number"], ["totalAmount", "Total Amount", "number"], ["paymentMethod", "Payment method", "text"], ["description", "Description", "textarea"], ["category", "Expense Category", "category"], ["expenseType", "Expense Type", "expenseType"], ["taxRegistrationNumber", "GST / TRN number", "text"], ["projectReference", "Project / reference", "text"]];
const approvalRequiredLabels = { documentDate: "Expense Date", totalAmount: "Total Amount", category: "Expense Category", expenseType: "Expense Type" };
const approvalRequiredFields = new Set(Object.keys(approvalRequiredLabels));
const statusTone = { Approved: "bg-emerald-100 text-emerald-700", Rejected: "bg-slate-200 text-slate-700", Failed: "bg-rose-100 text-rose-700", NeedsReview: "bg-amber-100 text-amber-800", Extracted: "bg-blue-100 text-blue-700" };

const money = (currency, amount) => `${currency || "INR"} ${Number(amount || 0).toLocaleString("en-IN")}`;
const today = () => new Date().toISOString().slice(0, 10);

export default function ExpenseExtractionPanel({ onApproved }) {
  const { addToast } = useToast();
  const [rows, setRows] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [selected, setSelected] = useState(null);
  const [form, setForm] = useState({});
  const [preview, setPreview] = useState("");
  const [reviewError, setReviewError] = useState("");

  const load = useCallback(async () => {
    try {
      setRows((await getExpenseExtractions()).extractions || []);
    } catch (error) {
      addToast(error.response?.data?.message || "Could not load receipt reviews.", "error");
    }
  }, [addToast]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);

  const upload = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setUploading(true);
    try {
      const data = await uploadExpenseDocument(file);
      if (data.duplicateWarning) addToast(data.duplicateWarning.message, "warning");
      addToast("AI expense draft created. Confirm the highlighted fields to post it.", "success");
      await load();
      open(data.extraction);
    } catch (error) {
      addToast(error.response?.data?.message || "Document upload failed.", "error");
    } finally {
      setUploading(false);
    }
  };

  const open = async (row) => {
    setSelected(row);
    setReviewError("");
    setForm(Object.fromEntries(editable.map(([key]) => [key, row[key] ?? ""])));
    if (preview) URL.revokeObjectURL(preview);
    setPreview("");
    try {
      const blob = await getExpenseDocumentBlob(row.document.id);
      setPreview(URL.createObjectURL(blob));
    } catch {
      addToast("Document preview is unavailable.", "error");
    }
  };

  const save = async () => {
    try {
      const data = await updateExpenseExtraction(selected.id, form);
      setSelected(data.extraction);
      setReviewError("");
      setForm(Object.fromEntries(editable.map(([key]) => [key, data.extraction[key] ?? ""])));
      addToast("Corrections saved.", "success");
      await load();
    } catch (error) {
      addToast(error.response?.data?.message || "Could not save corrections.", "error");
    }
  };

  const reprocess = async () => {
    try {
      const data = await reprocessExpenseExtraction(selected.id);
      setSelected(data.extraction);
      setReviewError("");
      setForm(Object.fromEntries(editable.map(([key]) => [key, data.extraction[key] ?? ""])));
      addToast("Document extraction completed again. Review the updated fields.", "success");
      await load();
    } catch (error) {
      addToast(error.response?.data?.message || "Could not reprocess the document.", "error");
    }
  };

  const approve = async () => {
    if (missingApprovalFields.length) {
      const message = `Fill ${missingApprovalFields.join(", ")} before approving.`;
      setReviewError(message);
      addToast(message, "error");
      return;
    }
    try {
      await updateExpenseExtraction(selected.id, form);
      await approveExpenseExtraction(selected.id);
      addToast("Expense approved, posted, and added to Expenses.", "success");
      setSelected(null);
      await load();
      onApproved?.();
    } catch (error) {
      const message = error.response?.data?.message || "Approval failed.";
      setReviewError(message);
      addToast(message, "error");
    }
  };

  const reject = async () => {
    const reason = window.prompt("Optional rejection reason:") ?? null;
    if (reason === null) return;
    try {
      await rejectExpenseExtraction(selected.id, reason);
      addToast("Extraction rejected. No expense was created.", "success");
      setSelected(null);
      await load();
    } catch (error) {
      addToast(error.response?.data?.message || "Rejection failed.", "error");
    }
  };

  const setField = (key, value) => {
    setForm((current) => ({ ...current, [key]: value }));
    if (reviewError) setReviewError("");
  };

  const smartFill = () => {
    setForm((current) => ({
      ...current,
      documentDate: current.documentDate || today(),
      currency: current.currency || "INR",
      category: current.category || "Other",
      expenseType: current.expenseType || "Indirect",
      description: current.description || [current.vendorName, current.documentNumber].filter(Boolean).join(" - ") || selected?.document?.originalFilename || "Uploaded bill",
    }));
    setReviewError("");
    addToast("AI helper filled the missing review fields. Confirm the amount before approval.", "success");
  };

  const isApprovalFieldMissing = (key) => {
    if (!approvalRequiredFields.has(key)) return false;
    if (key === "totalAmount") return !(Number(form[key]) > 0);
    return !form[key];
  };

  const missingApprovalFields = Object.entries(approvalRequiredLabels)
    .filter(([key]) => isApprovalFieldMissing(key))
    .map(([, label]) => label);

  const aiResolvedFields = Object.keys(approvalRequiredLabels).length - missingApprovalFields.length;
  const aiDraftState = missingApprovalFields.length ? `${aiResolvedFields}/4 approval fields ready` : "Ready for approval";

  const renderField = ([key, label, type]) => {
    const isRequired = approvalRequiredFields.has(key);
    const isMissing = isApprovalFieldMissing(key);
    const fieldShell = type === "textarea" ? "sm:col-span-2 text-xs font-bold text-slate-700" : "text-xs font-bold text-slate-700";
    const controlClass = `mt-1 w-full rounded-lg border px-2 text-sm outline-none transition focus:border-violet-400 focus:ring-2 focus:ring-violet-100 ${isMissing ? "border-rose-300 bg-rose-50" : "border-slate-200 bg-white"}`;
    const commonProps = { value: form[key] ?? "", onChange: (e) => setField(key, e.target.value) };

    return (
      <label key={key} className={fieldShell}>
        <span>{label}{isRequired && <span className="text-rose-500"> *</span>}</span>
        {type === "textarea" ? (
          <textarea {...commonProps} className={`${controlClass} min-h-20 py-2`} />
        ) : type === "select" ? (
          <select {...commonProps} className={`${controlClass} h-10`}>
            <option value="">Select</option>{["INR", "USD"].map((v) => <option key={v}>{v}</option>)}
          </select>
        ) : type === "category" ? (
          <select {...commonProps} className={`${controlClass} h-10`}>
            <option value="">Select category</option>{categories.map((v) => <option key={v}>{v}</option>)}
          </select>
        ) : type === "expenseType" ? (
          <select {...commonProps} className={`${controlClass} h-10`}>
            <option value="">Select type</option><option>Direct</option><option>Indirect</option>
          </select>
        ) : (
          <input type={type} step={type === "number" ? "0.01" : undefined} {...commonProps} className={`${controlClass} h-10`} />
        )}
        {isMissing && <span className="mt-1 block text-[11px] font-black text-rose-600">Required before approval.</span>}
      </label>
    );
  };

  return (
    <section className="overflow-hidden rounded-2xl border border-violet-200 bg-white p-4 shadow-[0_14px_34px_rgba(15,23,42,0.08)]">
      <div className="flex justify-end">
        <label className="inline-flex h-11 cursor-pointer items-center gap-2 rounded-xl bg-violet-700 px-4 text-sm font-black text-white shadow-lg shadow-violet-200 transition hover:bg-violet-800">
          <FiUpload />
          {uploading ? "Extracting..." : "Upload bill"}
          <input disabled={uploading} className="hidden" type="file" accept="image/jpeg,image/png,application/pdf,.jpg,.jpeg,.png,.pdf" onChange={upload} />
        </label>
      </div>

      {rows.length > 0 && <div className="mt-4 grid gap-3">
        {rows.length ? rows.map((row, index) => (
          <button key={row.id} onClick={() => open(row)} className="grid w-full grid-cols-[2rem_minmax(0,1fr)] gap-3 rounded-2xl border border-slate-200 bg-white p-4 text-left shadow-sm transition hover:-translate-y-0.5 hover:border-violet-200 hover:shadow-md md:grid-cols-[2rem_minmax(0,1fr)_auto] md:items-center">
            <span className="grid h-8 w-8 place-items-center rounded-full bg-violet-50 text-xs font-black text-violet-700">{index + 1}</span>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <p className="truncate text-sm font-black text-slate-950">{row.vendorName || row.document.originalFilename}</p>
                <span className={`rounded-full px-2 py-0.5 text-[10px] font-black ${statusTone[row.document.status] || "bg-slate-100 text-slate-700"}`}>{row.document.status}</span>
                {row.document.duplicateOfDocumentId && <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-black text-amber-700"><FiAlertTriangle /> Duplicate</span>}
              </div>
              <p className="mt-1 text-xs font-semibold text-slate-500">{row.documentNumber || "No bill number"} - Confidence {row.overallConfidence || "Needs review"}</p>
            </div>
            <div className="col-start-2 flex items-center justify-between gap-4 md:col-start-auto md:block md:text-right">
              <p className="num-tabular text-sm font-black text-slate-950">{money(row.currency, row.totalAmount)}</p>
              <p className="mt-1 text-xs font-black text-violet-700">{row.document.status === "Approved" ? "View record" : "Review details"}</p>
            </div>
          </button>
        )) : null}
      </div>}

      <Modal isOpen={!!selected} onClose={() => setSelected(null)} title="Review extracted expense">
        <div className="grid max-h-[75vh] gap-5 overflow-y-auto lg:grid-cols-2">
          <div className="min-h-80 rounded-xl border bg-slate-50 p-2">{preview && selected?.document?.mimeType?.startsWith("image/") ? <img src={preview} className="max-h-[65vh] w-full object-contain" alt="Uploaded expense document" /> : preview ? <iframe title="Uploaded expense PDF" src={preview} className="h-[65vh] w-full" /> : <div className="grid h-80 place-items-center text-slate-400"><FiFile size={36} /></div>}</div>
          <div className="space-y-3">
            {selected?.document?.duplicateOfDocumentId && <div className="rounded-xl bg-amber-50 p-3 text-sm font-bold text-amber-800">Potential duplicate document detected.</div>}
            {(selected?.validationWarnings || []).length > 0 && <div className="rounded-xl border border-amber-200 bg-amber-50 p-3"><p className="text-xs font-black text-amber-900">Validation warnings</p><ul className="mt-1 list-disc pl-4 text-xs text-amber-800">{selected.validationWarnings.map((warning, index) => <li key={`${warning}-${index}`}>{warning}</li>)}</ul></div>}
            {reviewError && <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm font-black text-rose-700">{reviewError}</div>}
            <div className="rounded-2xl border border-violet-200 bg-gradient-to-br from-violet-50 via-white to-cyan-50 p-4 shadow-sm">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2 text-xs font-black uppercase tracking-wide text-violet-700"><FiZap /> AI expense draft</div>
                  <p className="mt-1 text-sm font-black text-slate-950">{aiDraftState}</p>
                  <p className="mt-1 text-xs font-semibold text-slate-500">AI reads the bill, classifies it, and prepares the fields. You only confirm the missing details.</p>
                </div>
                <ActionButton variant="secondary" icon={FiZap} onClick={smartFill}>Smart fill</ActionButton>
              </div>
              <div className="mt-3 grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">
                {Object.entries(approvalRequiredLabels).map(([key, label]) => (
                  <div key={key} className={`rounded-xl border px-3 py-2 font-black ${isApprovalFieldMissing(key) ? "border-amber-200 bg-amber-50 text-amber-800" : "border-emerald-200 bg-emerald-50 text-emerald-700"}`}>
                    <span className="block text-[10px] uppercase text-slate-500">{label}</span>
                    {isApprovalFieldMissing(key) ? "Needs check" : "Filled"}
                  </div>
                ))}
              </div>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">{editable.map(renderField)}</div>
            <div className="rounded-xl bg-violet-50 p-3 text-xs text-violet-800">Confidence: Vendor {selected?.vendorConfidence}, Date {selected?.dateConfidence}, Total {selected?.totalConfidence}, Category {selected?.categoryConfidence}, Type {selected?.expenseTypeConfidence}, Overall {selected?.overallConfidence}.</div>
            {!["Approved", "Rejected"].includes(selected?.document?.status) && <div className="flex flex-wrap justify-end gap-2"><ActionButton variant="secondary" icon={FiRefreshCw} onClick={reprocess}>Retry extraction</ActionButton><ActionButton variant="danger" icon={FiX} onClick={reject}>Reject</ActionButton><ActionButton variant="secondary" icon={FiEye} onClick={save}>Save corrections</ActionButton><ActionButton icon={FiCheck} onClick={approve} disabled={missingApprovalFields.length > 0}>Approve expense</ActionButton></div>}
          </div>
        </div>
      </Modal>
    </section>
  );
}
