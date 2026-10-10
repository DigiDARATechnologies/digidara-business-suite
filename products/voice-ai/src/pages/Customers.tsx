import { Edit3, History, PhoneCall, Plus, Search, SlidersHorizontal, Trash2, X } from "lucide-react";
import { FormEvent, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import toast from "react-hot-toast";
import { useCampaigns } from "../api/campaigns";
import { useCallLogs, useRunUpload, useStartCall } from "../api/calls";
import { getErrorMessage } from "../api/client";
import { useAddCustomerField, useCustomerFields, useCustomers, useDeleteCustomer, useDeleteCustomerField, useSaveCustomer, useUpdateCustomerField } from "../api/customers";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Drawer } from "../components/ui/Drawer";
import { Modal } from "../components/ui/Modal";
import { Skeleton } from "../components/ui/Skeleton";
import type { Customer, CustomerField, CustomerPayload } from "../types";
import { formatDuration } from "../utils/formatDuration";
import { buildLeads, tierLabel, tierTone } from "../utils/leads";
import { normalizedStatus, statusTone } from "../utils/statusBadge";
import { isDigidaraWorkspace } from "../utils/workspace";
import "./Customers.css";

// investigated_course/internship_or_course/course_duration are DigiDARA's
// own ed-tech-specific fields (its own workspace's business, not a generic
// SaaS tenant field) — only show/collect them for DigiDARA's own workspace.
const COURSE_FIELDS = ["investigated_course", "internship_or_course", "course_duration"] as const;

const emptyCustomer: CustomerPayload = {
  name: "",
  email: "",
  phone: "",
  language: "english",
  investigated_course: "",
  internship_or_course: "",
  course_duration: "",
  custom_fields: {}
};

export function Customers() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const customers = useCustomers();
  const campaigns = useCampaigns();
  const calls = useCallLogs(false);
  const saveCustomer = useSaveCustomer();
  const deleteCustomer = useDeleteCustomer();
  const startCall = useStartCall();
  const runUpload = useRunUpload();
  // Multi-select: selected customers are called one after another through the
  // same queue Bulk Calling uses (never all at once).
  const [selectedIds, setSelectedIds] = useState<Set<number>>(new Set());
  const [bulkOpen, setBulkOpen] = useState(false);
  const [bulkCampaignId, setBulkCampaignId] = useState("");
  const [search, setSearch] = useState(searchParams.get("search") || "");
  const [sourceFilter, setSourceFilter] = useState<"all" | "inbound" | "outbound">("all");
  const [editing, setEditing] = useState<Customer | null>(null);
  const [formOpen, setFormOpen] = useState(false);
  const [form, setForm] = useState<CustomerPayload>(emptyCustomer);
  const [callCustomer, setCallCustomer] = useState<Customer | null>(null);
  const [historyCustomer, setHistoryCustomer] = useState<Customer | null>(null);
  const [campaignId, setCampaignId] = useState("");
  const [page, setPage] = useState(1);
  const pageSize = 8;
  const showCourseFields = isDigidaraWorkspace();
  const formFields = showCourseFields
    ? (["name", "email", "phone", "language", ...COURSE_FIELDS] as const)
    : (["name", "email", "phone", "language"] as const);
  // Every other workspace defines its own extra fields instead of the course ones.
  const customFields = useCustomerFields();
  const addField = useAddCustomerField();
  const deleteField = useDeleteCustomerField();
  const updateField = useUpdateCustomerField();
  const [editingFieldId, setEditingFieldId] = useState<number | null>(null);
  const [fieldsOpen, setFieldsOpen] = useState(false);
  const [newField, setNewField] = useState({ label: "", type: "text" as CustomerField["type"], options: [] as string[], draft: "" });

  const filtered = useMemo(() => {
    const term = search.toLowerCase();
    return (customers.data || [])
      .filter((customer) => sourceFilter === "all" || customer.source === sourceFilter)
      .filter((customer) =>
        [customer.name, customer.email, customer.phone || "", customer.language || ""]
          .join(" ")
          .toLowerCase()
          .includes(term)
      );
  }, [customers.data, search, sourceFilter]);

  const sourceCounts = useMemo(() => {
    const counts = { all: 0, inbound: 0, outbound: 0 };
    (customers.data || []).forEach((customer) => {
      counts.all += 1;
      counts[customer.source] += 1;
    });
    return counts;
  }, [customers.data]);

  function selectSourceFilter(next: "all" | "inbound" | "outbound") {
    setSourceFilter(next);
    setPage(1);
  }

  const paged = filtered.slice((page - 1) * pageSize, page * pageSize);
  const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const history = (calls.data || []).filter((log) => log.customer_id === historyCustomer?.id);

  const leads = useMemo(
    () => buildLeads(customers.data || [], calls.data || []),
    [customers.data, calls.data]
  );
  const leadByCustomerId = useMemo(() => {
    const map = new Map<number, (typeof leads)[number]>();
    leads.forEach((l) => map.set(l.customer.id, l));
    return map;
  }, [leads]);

  function openForm(customer?: Customer) {
    setEditing(customer || null);
    setForm(
      customer
        ? {
            name: customer.name,
            email: customer.email,
            phone: customer.phone || "",
            language: customer.language || "english",
            investigated_course: customer.investigated_course || "",
            internship_or_course: customer.internship_or_course || "",
            course_duration: customer.course_duration || "",
            custom_fields: { ...(customer.custom_fields || {}) }
          }
        : { ...emptyCustomer, custom_fields: {} }
    );
    setFormOpen(true);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const email = form.email.trim();
    if (!form.name.trim() || !/^[^\s@]+@[^\s@]+\.[A-Za-z]{2,63}$/.test(email)) {
      toast.error("Name and valid email are required.");
      return;
    }
    if (email.toLowerCase().endsWith(".cm")) {
      toast.error("Enter a valid email address; '.cm' is not accepted.");
      return;
    }
    const phone = form.phone?.trim() || "";
    if (!phone) {
      toast.error("Phone number is required.");
      return;
    }
    if (!/^\+?[\d\s().-]+$/.test(phone)) {
      toast.error("Phone number may contain only digits and phone formatting characters.");
      return;
    }
    try {
      // A dropdown option that was removed from the field can no longer be saved
      // (the server only accepts current options); drop such stale values.
      const definitions = customFields.data || [];
      const custom_fields = Object.fromEntries(
        Object.entries(form.custom_fields || {}).filter(([key, value]) => {
          const definition = definitions.find((item) => item.key === key);
          return definition ? definition.type !== "select" || definition.options.includes(value) : false;
        })
      );
      await saveCustomer.mutateAsync({ id: editing?.id, payload: { ...form, custom_fields } });
      toast.success(editing ? "Customer updated." : "Customer added.");
      setEditing(null);
      setFormOpen(false);
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  }

  async function submitNewField() {
    const label = newField.label.trim();
    if (!label) {
      toast.error("Give the field a name.");
      return;
    }
    // Whatever is still typed in the option box counts too (the user may not have pressed Enter).
    const options = commitOption(newField.options, newField.draft);
    if (newField.type === "select" && options.length === 0) {
      toast.error("Add at least one option for the dropdown.");
      return;
    }
    try {
      if (editingFieldId !== null) {
        const original = (customFields.data || []).find((item) => item.id === editingFieldId);
        if (original && original.type !== newField.type &&
            !confirm(`Change "${original.label}" from ${original.type} to ${newField.type}? Saved values that don't fit the new type will be cleared from customers.`)) {
          return;
        }
        const saved = await updateField.mutateAsync({ id: editingFieldId, label, type: newField.type, options: newField.type === "select" ? options : [] });
        toast.success(saved.cleared_values ? `Updated "${label}". Cleared ${saved.cleared_values} value(s) that no longer fit.` : `Updated "${label}".`);
      } else {
        await addField.mutateAsync({ label, type: newField.type, options: newField.type === "select" ? options : [] });
        toast.success(`Added "${label}".`);
      }
      setEditingFieldId(null);
      setNewField({ label: "", type: "text", options: [], draft: "" });
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  }

  function commitOption(current: string[], draft: string): string[] {
    const value = draft.trim();
    return value && !current.some((item) => item.toLowerCase() === value.toLowerCase()) ? [...current, value] : current;
  }

  function addOption() {
    setNewField((state) => ({ ...state, options: commitOption(state.options, state.draft), draft: "" }));
  }

  function startEditField(field: CustomerField) {
    setEditingFieldId(field.id);
    setNewField({ label: field.label, type: field.type, options: [...field.options], draft: "" });
  }

  function cancelEditField() {
    setEditingFieldId(null);
    setNewField({ label: "", type: "text", options: [], draft: "" });
  }

  async function removeField(field: CustomerField) {
    if (!confirm(`Remove the "${field.label}" field? Values already saved on customers are kept but no longer shown.`)) return;
    try {
      await deleteField.mutateAsync(field.id);
      if (editingFieldId === field.id) cancelEditField();
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  }

  async function runCall() {
    if (!callCustomer || !campaignId) {
      toast.error("Choose a campaign.");
      return;
    }
    try {
      const result = await startCall.mutateAsync({
        customerId: callCustomer.id,
        campaignId: Number(campaignId)
      });
      if (result.status === "number_setup_required") {
        toast.error(result.message, { duration: 8000 });
        setCallCustomer(null);
        navigate(result.setup_path || "/integrations/plivo-number");
      } else if (result.status === "simulated") {
        toast.error(`Simulation mode: ${result.message}`, { duration: 8000 });
      } else if (result.status === "failed") {
        toast.error(`Call failed: ${result.message}`, { duration: 8000 });
      } else {
        toast.success(result.message || "Call initiated!");
      }
      if (result.status !== "number_setup_required") setCallCustomer(null);
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  }

  function toggleSelected(id: number) {
    setSelectedIds((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function togglePage(select: boolean) {
    setSelectedIds((current) => {
      const next = new Set(current);
      paged.forEach((customer) => (select ? next.add(customer.id) : next.delete(customer.id)));
      return next;
    });
  }

  async function runBulkCall() {
    if (!bulkCampaignId) {
      toast.error("Choose a campaign.");
      return;
    }
    const chosen = (customers.data || []).filter((customer) => selectedIds.has(customer.id) && customer.phone);
    if (!chosen.length) {
      toast.error("None of the selected customers has a phone number.");
      return;
    }
    const cell = (value?: string | null) => `"${String(value ?? "").replace(/"/g, '""')}"`;
    const header = "name,phone,language,investigated_course,internship_or_course,course_duration";
    const rows = chosen.map((c) =>
      [c.name, c.phone, c.language, c.investigated_course, c.internship_or_course, c.course_duration].map(cell).join(",")
    );
    const file = new File([[header, ...rows].join("\n")], `selected-customers-${chosen.length}.csv`, { type: "text/csv" });
    try {
      const result = await runUpload.mutateAsync({ file, campaignId: Number(bulkCampaignId) });
      toast.success(result.message || `Calling ${chosen.length} customers one after another.`, { duration: 6000 });
      setBulkOpen(false);
      setSelectedIds(new Set());
      navigate("/bulk-calling");
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  }

  async function removeCustomer(customer: Customer) {
    if (!confirm(`Delete ${customer.name}?`)) return;
    try {
      await deleteCustomer.mutateAsync(customer.id);
      toast.success("Customer deleted.");
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  }

  if (customers.isLoading) return <Skeleton className="h-[70vh]" />;

  return (
    <>
      <div className="page-head">
        <div>
          <h1 className="text-2xl font-extrabold">Customers</h1>
          <p className="text-sm text-slate-500">Manage leads and launch campaign calls.</p>
        </div>
        <Button onClick={() => openForm()}>
          <Plus size={16} />
          Add customer
        </Button>
      </div>

      <Card>
        <div className="source-filter-tabs" role="tablist" aria-label="Filter customers by source">
          {(["all", "inbound", "outbound"] as const).map((key) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={sourceFilter === key}
              className={`source-filter-tab ${sourceFilter === key ? "active" : ""}`}
              onClick={() => selectSourceFilter(key)}
            >
              {key === "all" ? "All" : key === "inbound" ? "Inbound" : "Outbound"}
              <span className="source-filter-count">{sourceCounts[key]}</span>
            </button>
          ))}
        </div>

        <div className="customers-toolbar">
          <label className="relative w-full md:max-w-sm">
            <Search className="absolute left-3 top-2.5 text-slate-400" size={18} />
            <input className="field pl-10" placeholder="Search customers" value={search} onChange={(event) => setSearch(event.target.value)} />
          </label>
          <p className="text-sm font-semibold text-slate-500">{filtered.length} customers</p>
          {selectedIds.size > 0 && (
            <div className="flex items-center gap-2">
              <Button onClick={() => setBulkOpen(true)}>
                <PhoneCall size={16} />
                Call selected ({selectedIds.size})
              </Button>
              <Button variant="secondary" onClick={() => setSelectedIds(new Set())}>Clear</Button>
            </div>
          )}
        </div>

        <div className="customers-table table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th className="w-10">
                  <input
                    type="checkbox"
                    aria-label="Select all customers on this page"
                    checked={paged.length > 0 && paged.every((customer) => selectedIds.has(customer.id))}
                    onChange={(event) => togglePage(event.target.checked)}
                  />
                </th>
                <th>Name</th>
                <th>Phone</th>
                <th className="type-cell">Type</th>
                <th>Language</th>
                {showCourseFields && <th>Course</th>}
                <th>Lead</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {paged.map((customer) => (
                <tr key={customer.id}>
                  <td>
                    <input
                      type="checkbox"
                      aria-label={`Select ${customer.name}`}
                      checked={selectedIds.has(customer.id)}
                      onChange={() => toggleSelected(customer.id)}
                    />
                  </td>
                  <td>
                    <p className="font-bold text-slate-900">{customer.name}</p>
                    <p className="text-xs text-slate-500">{customer.email}</p>
                  </td>
                  <td>{customer.phone || "--"}</td>
                  <td className="type-cell">
                    <Badge tone={customer.source === "inbound" ? "blue" : "gray"}>
                      {customer.source === "inbound" ? "Inbound" : "Outbound"}
                    </Badge>
                  </td>
                  <td>{customer.language || "--"}</td>
                  {showCourseFields && <td>{customer.investigated_course || "--"}</td>}
                  <td>
                    {leadByCustomerId.get(customer.id) && (
                      <Badge tone={tierTone[leadByCustomerId.get(customer.id)!.tier]}>
                        {tierLabel[leadByCustomerId.get(customer.id)!.tier]}
                      </Badge>
                    )}
                  </td>
                  <td>
                    <div className="flex gap-2">
                      <button className="icon-btn" title="Call now" onClick={() => setCallCustomer(customer)}>
                        <PhoneCall size={16} />
                      </button>
                      <button className="icon-btn" title="Customer 360" onClick={() => navigate(`/customers/${customer.id}`)}>
                        <History size={16} />
                      </button>
                      <button className="icon-btn" title="Edit" onClick={() => openForm(customer)}>
                        <Edit3 size={16} />
                      </button>
                      <button className="icon-btn" title="Delete" onClick={() => removeCustomer(customer)}>
                        <Trash2 size={16} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="space-y-3 md:hidden">
          {paged.map((customer) => (
            <article className="customer-mobile-card" key={customer.id}>
              <div className="flex items-center justify-between">
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    aria-label={`Select ${customer.name}`}
                    checked={selectedIds.has(customer.id)}
                    onChange={() => toggleSelected(customer.id)}
                  />
                  <span className="font-bold">{customer.name}</span>
                </label>
                <Badge tone={customer.source === "inbound" ? "blue" : "gray"}>
                  {customer.source === "inbound" ? "Inbound" : "Outbound"}
                </Badge>
              </div>
              <p className="text-sm text-slate-500">{customer.email}</p>
              <p className="mt-2 text-sm">{customer.phone || "--"} · {customer.language || "--"}</p>
              <div className="mt-3 flex gap-2">
                <Button variant="secondary" onClick={() => setCallCustomer(customer)}>
                  <PhoneCall size={15} />
                  Call
                </Button>
                <Button variant="ghost" onClick={() => openForm(customer)}>
                  <Edit3 size={15} />
                  Edit
                </Button>
              </div>
            </article>
          ))}
        </div>

        <div className="mt-4 flex items-center justify-between">
          <Button variant="secondary" disabled={page === 1} onClick={() => setPage(page - 1)}>
            Previous
          </Button>
          <span className="text-sm font-semibold text-slate-500">Page {page} of {pages}</span>
          <Button variant="secondary" disabled={page === pages} onClick={() => setPage(page + 1)}>
            Next
          </Button>
        </div>
      </Card>

      <Modal title={editing ? "Edit customer" : "Add customer"} open={formOpen} onClose={() => setFormOpen(false)}>
        <form className="grid gap-4 md:grid-cols-2" onSubmit={submit}>
          {!showCourseFields && (
            <div className="md:col-span-2">
              <Button type="button" variant="secondary" onClick={() => setFieldsOpen((open) => !open)}>
                <SlidersHorizontal size={15} />
                Add fields
              </Button>
              {fieldsOpen && (
                <div className="mt-3 space-y-3 rounded-xl border border-slate-200 p-3">
                  {(customFields.data || []).length > 0 && (
                    <ul className="space-y-1">
                      {(customFields.data || []).map((field) => (
                        <li key={field.id} className="flex items-center justify-between text-sm">
                          <span>{field.label} <span className="text-slate-400">({field.type === "select" ? `dropdown: ${field.options.join(", ")}` : field.type})</span></span>
                          <span className="flex gap-1">
                            <button type="button" className="icon-btn" title="Edit field" onClick={() => startEditField(field)}>
                              <Edit3 size={14} />
                            </button>
                            <button type="button" className="icon-btn" title="Remove field" onClick={() => removeField(field)}>
                              <X size={14} />
                            </button>
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                  <div className="grid gap-3 md:grid-cols-2">
                    <label>
                      <span className="label">Field name</span>
                      <input className="field" value={newField.label} maxLength={60} placeholder="e.g. Budget" onChange={(event) => setNewField({ ...newField, label: event.target.value })} />
                    </label>
                    <label>
                      <span className="label">Type</span>
                      <select className="field" value={newField.type} onChange={(event) => setNewField({ ...newField, type: event.target.value as CustomerField["type"] })}>
                        <option value="text">Text</option>
                        <option value="number">Number</option>
                        <option value="date">Date</option>
                        <option value="select">Dropdown</option>
                      </select>
                    </label>
                    {newField.type === "select" && (
                      <div className="md:col-span-2">
                        <span className="label">Options ({newField.options.length} added)</span>
                        <div className="flex gap-2">
                          <input
                            className="field"
                            value={newField.draft}
                            maxLength={80}
                            placeholder="Type an option, press Enter"
                            onChange={(event) => setNewField({ ...newField, draft: event.target.value })}
                            onKeyDown={(event) => {
                              if (event.key === "Enter") {
                                event.preventDefault();
                                addOption();
                              }
                            }}
                          />
                          <Button type="button" variant="secondary" onClick={addOption}>Add option</Button>
                        </div>
                        {newField.options.length > 0 && (
                          <div className="mt-2 flex flex-wrap gap-2">
                            {newField.options.map((option) => (
                              <span key={option} className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-3 py-1 text-sm">
                                {option}
                                <button type="button" title="Remove option" onClick={() => setNewField((state) => ({ ...state, options: state.options.filter((item) => item !== option) }))}>
                                  <X size={12} />
                                </button>
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                  <div className="flex gap-2">
                    <Button type="button" disabled={addField.isPending || updateField.isPending} onClick={submitNewField}>
                      {editingFieldId !== null ? "Save field" : "Add field"}
                    </Button>
                    {editingFieldId !== null && (
                      <Button type="button" variant="secondary" onClick={cancelEditField}>Cancel</Button>
                    )}
                  </div>
                </div>
              )}
            </div>
          )}
          {formFields.map((field) => (
            <label key={field} className={field === "investigated_course" ? "md:col-span-2" : ""}>
              <span className="label">{field === "phone" ? "phone *" : field.replace(/_/g, " ")}</span>
              <input className="field" required={field === "phone"} value={form[field] || ""} onChange={(event) => setForm({ ...form, [field]: event.target.value })} />
            </label>
          ))}
          {!showCourseFields && (customFields.data || []).map((field) => (
            <label key={field.key}>
              <span className="label">{field.label}</span>
              {field.type === "select" ? (
                <select className="field" value={form.custom_fields?.[field.key] || ""} onChange={(event) => setForm({ ...form, custom_fields: { ...form.custom_fields, [field.key]: event.target.value } })}>
                  <option value="">--</option>
                  {field.options.map((option) => <option key={option} value={option}>{option}</option>)}
                </select>
              ) : (
                <input
                  className="field"
                  type={field.type === "number" ? "number" : field.type === "date" ? "date" : "text"}
                  value={form.custom_fields?.[field.key] || ""}
                  onChange={(event) => setForm({ ...form, custom_fields: { ...form.custom_fields, [field.key]: event.target.value } })}
                />
              )}
            </label>
          ))}
          <div className="flex gap-3 md:col-span-2">
            <Button disabled={saveCustomer.isPending}>Save</Button>
            <Button type="button" variant="secondary" onClick={() => setFormOpen(false)}>Cancel</Button>
          </div>
        </form>
      </Modal>

      <Modal title={`Call ${selectedIds.size} selected customers`} open={bulkOpen} onClose={() => setBulkOpen(false)}>
        <div className="space-y-4">
          <p className="text-sm text-slate-500">
            They are called one after another; each call starts when the previous one ends. Follow progress on Bulk Calling.
          </p>
          <label>
            <span className="label">Campaign</span>
            <select className="field" value={bulkCampaignId} onChange={(event) => setBulkCampaignId(event.target.value)}>
              <option value="">Select campaign</option>
              {(campaigns.data || []).map((campaign) => (
                <option key={campaign.id} value={campaign.id}>{campaign.campaign_name}</option>
              ))}
            </select>
          </label>
          <Button onClick={runBulkCall} disabled={runUpload.isPending}>
            <PhoneCall size={16} />
            Start calls
          </Button>
        </div>
      </Modal>

      <Modal title={`Call ${callCustomer?.name || ""}`} open={Boolean(callCustomer)} onClose={() => setCallCustomer(null)}>
        <div className="space-y-4">
          <label>
            <span className="label">Campaign</span>
            <select className="field" value={campaignId} onChange={(event) => setCampaignId(event.target.value)}>
              <option value="">Select campaign</option>
              {(campaigns.data || []).map((campaign) => (
                <option key={campaign.id} value={campaign.id}>{campaign.campaign_name}</option>
              ))}
            </select>
          </label>
          <Button onClick={runCall} disabled={startCall.isPending}>
            <PhoneCall size={16} />
            Start call
          </Button>
        </div>
      </Modal>

      <Drawer title={`${historyCustomer?.name || "Customer"} — Call History`} open={Boolean(historyCustomer)} onClose={() => setHistoryCustomer(null)}>
        <div className="space-y-4">
          {!history.length && (
            <p className="py-8 text-center text-sm text-slate-400">No call history yet for this customer.</p>
          )}
          {history.map((log) => (
            <div key={log.id} className="rounded-xl border border-slate-100 bg-white shadow-sm">
              <div className="flex items-center justify-between border-b border-slate-50 px-4 py-3">
                <Badge tone={statusTone(log.status, log.call_status)}>
                  {normalizedStatus(log.status, log.call_status)}
                </Badge>
                <span className="text-sm font-bold tabular-nums text-slate-700">
                  {formatDuration(log.duration)}
                </span>
              </div>
              {log.summary && (
                <div className="px-4 py-3">
                  <p className="label">AI Summary</p>
                  <p className="mt-1 text-sm leading-relaxed text-slate-700">{log.summary}</p>
                </div>
              )}
              {log.transcript && (
                <details className="px-4 pb-3">
                  <summary className="label cursor-pointer py-2 hover:text-indigo-700">
                    Full transcript ▸
                  </summary>
                  <p className="mt-2 whitespace-pre-wrap text-xs leading-relaxed text-slate-600">
                    {log.transcript}
                  </p>
                </details>
              )}
              {!log.summary && !log.transcript && (
                <p className="px-4 py-3 text-sm text-slate-400">No transcript or summary recorded.</p>
              )}
            </div>
          ))}
        </div>
      </Drawer>
    </>
  );
}
