import { useEffect, useMemo, useState } from "react";
import { IconChevronLeft, IconChevronRight, IconDownload, IconEdit, IconSearch, IconTrash } from "@tabler/icons-react";
import { useSearchParams } from "react-router-dom";
import api from "../api/client";
import Badge from "../components/UI/Badge.jsx";
import Button from "../components/UI/Button.jsx";
import Card from "../components/UI/Card.jsx";
import Drawer from "../components/UI/Drawer.jsx";
import KpiCard from "../components/UI/KpiCard.jsx";
import Toast from "../components/UI/Toast.jsx";
import DataTable from "../components/shared/DataTable.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { sentenceCase } from "../utils/text.js";
import { can } from "../permissions.js";
import CustomFields from "../components/shared/CustomFields.jsx";
import { fieldDisplay, applicableValues } from "../utils/customFields.js";
import CustomFilters from "../components/shared/CustomFilters.jsx";

const emptyOverview = { total: 0, active: 0, followup: 0, inactive: 0, contact_overdue: 0, segments: {} };
const segments = [
  ["all", "All customers"],
  ["academic", "Academic total"],
  ["course", "Courses"],
  ["internship", "Internships"],
  ["project", "Projects"],
];

export default function Customers() {
  const { user } = useAuth();
  const [searchParams] = useSearchParams();
  const requestedSearch = searchParams.get("search") || "";
  const [items, setItems] = useState([]);
  const [overview, setOverview] = useState(emptyOverview);
  const [filters, setFilters] = useState({ search: requestedSearch, status: "", attention: "", segment: "all", page: 1 });
  const [pagination, setPagination] = useState({ total: 0, pages: 1 });
  const [selected, setSelected] = useState(null);
  const [customer360, setCustomer360] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loading360, setLoading360] = useState(false);
  const [tab360, setTab360] = useState("overview");
  const [noteForm, setNoteForm] = useState({ note: "", note_type: "general" });
  const [docForm, setDocForm] = useState({ file: null, description: "" });
  const [toast, setToast] = useState(null);
  const [exporting, setExporting] = useState(false);
  const [configuration, setConfiguration] = useState(null);
  const [editingCustomer, setEditingCustomer] = useState(false);
  const [editForm, setEditForm] = useState({});
  const [savingCustomer, setSavingCustomer] = useState(false);
  const [deletingCustomerId, setDeletingCustomerId] = useState(null);
  const [assignees, setAssignees] = useState([]);
  const customerFields = configuration?.entities?.customers?.fields || [];
  const canAssignCustomer = can(user, "leads", "assign");
  const customFilterKey = JSON.stringify(Object.entries(filters).filter(([key]) => key.startsWith("cf_")));
  useEffect(() => { api.get("/settings/lead-customization").then(({ data }) => setConfiguration(data)).catch(() => setToast({ type: "error", message: "Could not load customer fields" })); }, []);
  useEffect(() => {
    if (!canAssignCustomer) return;
    api.get("/leads/assignees").then(({ data }) => setAssignees(data)).catch(() => setToast({ type: "error", message: "Could not load staff list" }));
  }, [canAssignCustomer]);

  const load = () => {
    setLoading(true);
    const params = Object.fromEntries(Object.entries(filters).filter(([, value]) => value !== "" && value !== "all"));
    Promise.all([api.get("/customers", { params }), api.get("/customers/overview")])
      .then(([list, summary]) => {
        setItems(list.data.items);
        setPagination({ total: list.data.total, pages: list.data.pages || 1 });
        setOverview(summary.data);
      })
      .catch(() => setToast({ type: "error", message: "Could not load customers" }))
      .finally(() => setLoading(false));
  };

  useEffect(() => { load(); }, [filters.search, filters.status, filters.attention, filters.segment, filters.page, customFilterKey]);

  useEffect(() => {
    setFilters((old) => old.search === requestedSearch ? old : { ...old, search: requestedSearch, page: 1 });
  }, [requestedSearch]);

  useEffect(() => {
    if (!selected?.id) {
      setCustomer360(null);
      setTab360("overview");
      return;
    }
    setLoading360(true);
    api.get(`/customers/${selected.id}/360`)
      .then(({ data }) => setCustomer360(data))
      .catch(() => setToast({ type: "error", message: "Could not load customer details" }))
      .finally(() => setLoading360(false));
  }, [selected?.id]);

  const current = customer360?.customer || selected;
  const healthTone = useMemo(() => customer360?.health?.label === "healthy" ? "teal" : customer360?.health?.label === "risk" ? "red" : "amber", [customer360]);
  const setFilter = (changes) => setFilters((old) => ({ ...old, ...changes, page: changes.page || 1 }));
  const reload360 = () => selected?.id && api.get(`/customers/${selected.id}/360`).then(({ data }) => { setCustomer360(data); setSelected(data.customer); });

  const exportCustomers = () => {
    if (exporting) return;
    setExporting(true);
    const params = Object.fromEntries(Object.entries(filters).filter(([key, value]) => key !== "page" && value !== "" && value !== "all"));
    downloadCsv("/customers/export", "customers.csv", params)
      .then(() => setToast({ type: "success", message: "Customer export downloaded." }))
      .catch((error) => setToast({ type: "error", message: error.response?.data?.message || "Customer export failed." }))
      .finally(() => setExporting(false));
  };

  const startCustomerEdit = (customer = current) => {
    setEditForm({
      name: customer.name || "",
      phone: customer.phone || "",
      email: customer.email || "",
      company: customer.company || "",
      service: customer.service || "",
      value: customer.value ?? 0,
      status: customer.status || "active",
      assigned_to: customer.assigned_to ? String(customer.assigned_to) : "",
      last_contact: customer.last_contact || "",
      rating: customer.rating ? String(customer.rating) : "",
      notes: customer.notes || "",
      custom_fields: { ...(customer.custom_fields || {}) },
    });
    setEditingCustomer(true);
  };

  const editCustomerFromList = (event, customer) => {
    event.stopPropagation();
    setCustomer360(null);
    setSelected(customer);
    setTab360("overview");
    startCustomerEdit(customer);
  };

  const saveCustomer = (event) => {
    event.preventDefault();
    if (savingCustomer) return;
    setSavingCustomer(true);
    const payload = {
      name: editForm.name?.trim(),
      phone: editForm.phone?.trim(),
      email: editForm.email?.trim() || null,
      company: editForm.company?.trim() || null,
      service: editForm.service?.trim(),
      value: Number(editForm.value || 0),
      status: editForm.status,
      last_contact: editForm.last_contact || null,
      rating: editForm.rating ? Number(editForm.rating) : null,
      notes: editForm.notes?.trim() || null,
      custom_fields: applicableValues(customerFields, editForm.custom_fields || {}),
    };
    if (canAssignCustomer) payload.assigned_to = editForm.assigned_to ? Number(editForm.assigned_to) : null;
    api.put(`/customers/${selected.id}`, payload)
      .then(({ data }) => {
        setCustomer360((old) => old ? { ...old, customer: data } : old);
        setSelected(data);
        setEditingCustomer(false);
        setToast({ type: "success", message: "Customer details saved to the database" });
        load();
        reload360();
      })
      .catch((error) => setToast({ type: "error", message: error.response?.data?.message || "Customer update failed" }))
      .finally(() => setSavingCustomer(false));
  };

  const addNote = (event) => {
    event.preventDefault();
    api.post(`/customers/${current.id}/notes`, noteForm)
      .then(() => { setNoteForm({ note: "", note_type: "general" }); setToast({ type: "success", message: "Note added" }); reload360(); })
      .catch(() => setToast({ type: "error", message: "Note save failed" }));
  };

  const deleteCustomer = (event, customer = current) => {
    event?.stopPropagation();
    if (!customer || deletingCustomerId || !window.confirm(`Delete customer “${customer.name}”? Their source lead will be reopened so the relationship history is preserved.`)) return;
    setDeletingCustomerId(customer.id);
    api.delete(`/customers/${customer.id}`)
      .then(() => {
        setEditingCustomer(false);
        setCustomer360(null);
        setSelected(null);
        setToast({ type: "success", message: "Customer deleted; source lead reopened" });
        load();
      })
      .catch((error) => setToast({ type: "error", message: error.response?.data?.message || "Customer delete failed" }))
      .finally(() => setDeletingCustomerId(null));
  };

  const addDocument = async (event) => {
    event.preventDefault();
    if (!docForm.file) return;
    if (docForm.file.size > 5 * 1024 * 1024) {
      setToast({ type: "error", message: "Documents must be 5 MB or smaller" });
      return;
    }
    const content = await fileToBase64(docForm.file);
    api.post(`/customers/${current.id}/documents`, {
      file_name: docForm.file.name,
      mime_type: docForm.file.type,
      file_size: docForm.file.size,
      content_base64: content,
      description: docForm.description,
    }).then(() => { setDocForm({ file: null, description: "" }); setToast({ type: "success", message: "Document uploaded" }); reload360(); })
      .catch((error) => setToast({ type: "error", message: error.response?.data?.message || "Upload failed" }));
  };

  const downloadDocument = (doc) => api.get(`/customers/${current.id}/documents/${doc.id}`, { responseType: "blob" }).then((response) => {
    const url = URL.createObjectURL(response.data);
    const link = document.createElement("a");
    link.href = url;
    link.download = doc.file_name;
    link.click();
    URL.revokeObjectURL(url);
  });

  const cols = [
    { label: "Customer", key: "name", render: (row) => <div className="customer-name-cell"><strong>{row.name}</strong><small>{row.phone}{row.email ? ` · ${row.email}` : ""}</small></div> },
    ...(!configuration?.business_neutral ? [{ label: "Business", key: "service", render: (row) => <><strong>{row.interest || row.service}</strong><small>{categoryLabel(row.lead_category)}</small></> }] : []),
    { label: "Assigned Staff", key: "assigned_name", render: (row) => row.assigned_name || "Unassigned" },
    { label: "Last contact", key: "last_contact", render: (row) => row.last_contact ? formatDate(row.last_contact) : "Never" },
    { label: "Status", key: "status", render: (row) => <Badge tone={row.status === "active" ? "teal" : "amber"}>{row.status === "followup" ? "Follow-up" : row.status}</Badge> },
    ...customerFields.filter((field) => field.active !== false && field.show_table).map((field) => ({ key: field.key, label: field.label, render: (row) => fieldDisplay(field, row.custom_fields?.[field.key]) })),
    ...(can(user, "customers", "update") || can(user, "customers", "delete") ? [{ label: "Actions", key: "actions", render: (row) => <div className="row-actions">{can(user, "customers", "update") && <Button variant="secondary" type="button" onClick={(event) => editCustomerFromList(event, row)}><IconEdit size={15} />Edit</Button>}{can(user, "customers", "delete") && <Button variant="secondary" type="button" disabled={deletingCustomerId === row.id} onClick={(event) => deleteCustomer(event, row)}><IconTrash size={15} />{deletingCustomerId === row.id ? "Deleting..." : "Delete"}</Button>}</div> }] : []),
  ];

  return <div className="page customers-page">
    <div className="customer-kpis">
      <KpiCard label="Total Customers" value={overview.total} sub="All converted relationships" onClick={() => setFilter({ status: "", attention: "", segment: "all" })} />
      <KpiCard label="Active Customers" value={overview.active} sub="Currently being served" color="teal" onClick={() => setFilter({ status: "active", attention: "", segment: "all" })} />
      <KpiCard label="Follow-up Needed" value={overview.followup} sub="Marked for next action" color="amber" onClick={() => setFilter({ status: "followup", attention: "", segment: "all" })} />
      <KpiCard label="Inactive Customers" value={overview.inactive} sub="Not currently being served" onClick={() => setFilter({ status: "inactive", attention: "", segment: "all" })} />
      <KpiCard label="Contact Overdue" value={overview.contact_overdue} sub="No contact in 7+ days" color="red" onClick={() => setFilter({ status: "", attention: "contact_overdue", segment: "all" })} />
    </div>

    <Card className="customer-toolbar">
      <div className="customer-segments">
        {(configuration?.business_neutral ? segments.slice(0, 1) : segments).map(([key, label]) => <button key={key} className={filters.segment === key ? "active" : ""} onClick={() => setFilter({ segment: key })}>{label}<small>{key === "all" ? overview.total : overview.segments?.[key] || 0}</small></button>)}
      </div>
      {!configuration?.business_neutral && <p className="customer-count-guide"><strong>How totals relate:</strong> Academic total already includes Courses and Internships, so those three badges should not be added together. Contact overdue is an overlapping attention list, not another customer status.</p>}
      <form className="customer-search" onSubmit={(event) => { event.preventDefault(); setFilter({ page: 1 }); load(); }}>
        <IconSearch size={17} /><input aria-label="Search customers" placeholder="Search name, phone or email" value={filters.search} onChange={(event) => setFilters((old) => ({ ...old, search: event.target.value }))} />
        <Button>Search</Button>
        {can(user, "customers", "export") && <Button variant="secondary" type="button" disabled={exporting} onClick={exportCustomers}><IconDownload size={16} />{exporting ? "Exporting..." : "Export"}</Button>}
      </form>
      <div className="form-grid"><CustomFilters fields={customerFields} values={filters} onChange={(key, value) => setFilter({ [key]: value })} /></div>
    </Card>

    <div className="desktop-customer-table"><DataTable columns={cols} data={items} loading={loading} onRow={(customer) => { setCustomer360(null); setSelected(customer); }} empty="No customers match this view." /></div>
    <div className="mobile-customer-list">
      {items.map((row) => <article className="mobile-customer-card" key={row.id} role="button" tabIndex="0" onClick={() => { setCustomer360(null); setSelected(row); }} onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") { setCustomer360(null); setSelected(row); } }}>
        <header><div><strong>{row.name}</strong><span>{row.phone}</span></div><Badge tone={row.status === "active" ? "teal" : "amber"}>{row.status === "followup" ? "Follow-up" : row.status}</Badge></header>
        <div><span>Business</span><strong>{row.interest || row.service}</strong></div>
        <footer><span>{row.assigned_name || "Unassigned"}</span><span>Last contact: {row.last_contact ? formatDate(row.last_contact) : "Never"}</span>{can(user, "customers", "update") && <Button variant="secondary" type="button" onClick={(event) => editCustomerFromList(event, row)}><IconEdit size={15} />Edit</Button>}{can(user, "customers", "delete") && <Button variant="secondary" type="button" disabled={deletingCustomerId === row.id} onClick={(event) => deleteCustomer(event, row)}><IconTrash size={15} />Delete</Button>}</footer>
      </article>)}
      {!loading && !items.length && <div className="empty">No customers match this view.</div>}
    </div>
    {pagination.pages > 1 && <div className="list-pagination"><span>{pagination.total} customers</span><div><button disabled={filters.page <= 1} onClick={() => setFilter({ page: filters.page - 1 })}><IconChevronLeft size={16} />Previous</button><strong>Page {filters.page} of {pagination.pages}</strong><button disabled={filters.page >= pagination.pages} onClick={() => setFilter({ page: filters.page + 1 })}>Next<IconChevronRight size={16} /></button></div></div>}

    <Drawer open={Boolean(selected)} title={current?.name || "Customer"} onClose={() => { setEditingCustomer(false); setCustomer360(null); setSelected(null); }}>
      {selected && <div className="customer-360">
        {loading360 && <div className="skeleton table-skeleton" />}
        {!loading360 && current && <>
          <div className="customer-hero"><div><Badge tone={healthTone}>{customer360?.health?.label || current.status}</Badge><h2>{current.name}</h2><p>{current.service}</p></div><div className="health-score"><strong>{customer360?.health?.score ?? "--"}%</strong><span>Health</span></div></div>
          <div className="customer-facts"><div><span>Phone</span><strong>{current.phone}</strong></div><div><span>Email</span><strong>{current.email || "-"}</strong></div><div><span>Company</span><strong>{current.company || "-"}</strong></div><div><span>Assigned Staff</span><strong>{current.assigned_name || "Unassigned"}</strong></div></div>
          <div className="tabs compact-tabs">{[["overview", "Overview"], ["activity", "Activity"], ["work", "Work & notes"], ["files", "Files"]].map(([key, label]) => <button key={key} className={tab360 === key ? "active" : ""} onClick={() => setTab360(key)}>{label}</button>)}</div>

          {tab360 === "overview" && <div className="customer-section">
            <div className="customer-metrics"><div><strong>{customer360?.health?.open_tasks || 0}</strong><span>Open tasks</span></div><div><strong>{customer360?.health?.overdue_tasks || 0}</strong><span>Overdue</span></div><div><strong>{customer360?.health?.message_count || 0}</strong><span>Messages</span></div></div>
            <div className="next-action"><strong>Next action</strong><p>{customer360?.ai_summary?.next_action || "No pending action"}</p></div>
            <div className="customer-edit-head"><h3>Customer details</h3><div className="row-actions">{can(user, "customers", "update") && !editingCustomer && <Button variant="secondary" type="button" onClick={() => startCustomerEdit()}><IconEdit size={16} />Edit all fields</Button>}{can(user, "customers", "delete") && !editingCustomer && <Button variant="secondary" type="button" disabled={deletingCustomerId === current.id} onClick={(event) => deleteCustomer(event)}><IconTrash size={16} />{deletingCustomerId === current.id ? "Deleting..." : "Delete customer"}</Button>}</div></div>
            {editingCustomer ? <form className="form-grid customer-edit-form" onSubmit={saveCustomer}>
              <label className="field"><span>Name *</span><input value={editForm.name || ""} onChange={(event) => setEditForm((old) => ({ ...old, name: event.target.value }))} required /></label>
              <label className="field"><span>Phone *</span><input value={editForm.phone || ""} onChange={(event) => setEditForm((old) => ({ ...old, phone: event.target.value }))} required /></label>
              <label className="field"><span>Email</span><input type="email" value={editForm.email || ""} onChange={(event) => setEditForm((old) => ({ ...old, email: event.target.value }))} /></label>
              <label className="field"><span>Company</span><input value={editForm.company || ""} onChange={(event) => setEditForm((old) => ({ ...old, company: event.target.value }))} /></label>
              <label className="field"><span>Service *</span><input value={editForm.service || ""} onChange={(event) => setEditForm((old) => ({ ...old, service: event.target.value }))} required /></label>
              <label className="field"><span>Customer value</span><input type="number" min="0" step="1" value={editForm.value ?? 0} onChange={(event) => setEditForm((old) => ({ ...old, value: event.target.value }))} /></label>
              <label className="field"><span>Relationship status</span><select value={editForm.status || "active"} onChange={(event) => setEditForm((old) => ({ ...old, status: event.target.value }))}><option value="active">Active</option><option value="followup">Follow-up needed</option><option value="inactive">Inactive</option></select></label>
              <label className="field"><span>Last contacted</span><input type="date" value={editForm.last_contact || ""} onChange={(event) => setEditForm((old) => ({ ...old, last_contact: event.target.value }))} /></label>
              <label className="field"><span>Rating</span><select value={editForm.rating || ""} onChange={(event) => setEditForm((old) => ({ ...old, rating: event.target.value }))}><option value="">Not rated</option>{[1, 2, 3, 4, 5].map((rating) => <option value={rating} key={rating}>{rating} / 5</option>)}</select></label>
              {canAssignCustomer && <label className="field"><span>Assigned staff</span><select value={editForm.assigned_to || ""} onChange={(event) => setEditForm((old) => ({ ...old, assigned_to: event.target.value }))}><option value="">Unassigned</option>{current.assigned_to && !assignees.some((staff) => staff.id === current.assigned_to) && <option value={current.assigned_to}>{current.assigned_name || "Current assignee"}</option>}{assignees.map((staff) => <option value={staff.id} key={staff.id}>{staff.name}{staff.department ? ` - ${staff.department}` : ""}</option>)}</select></label>}
              <label className="field wide"><span>Relationship notes</span><textarea value={editForm.notes || ""} onChange={(event) => setEditForm((old) => ({ ...old, notes: event.target.value }))} /></label>
              {customerFields.some((field) => field.active !== false) && <div className="wide"><CustomFields fields={customerFields} values={editForm.custom_fields || {}} onChange={(key, value) => setEditForm((old) => ({ ...old, custom_fields: { ...(old.custom_fields || {}), [key]: value } }))} /></div>}
              <div className="wide customer-edit-actions"><Button type="submit" disabled={savingCustomer}>{savingCustomer ? "Saving..." : "Save all changes"}</Button><Button variant="secondary" type="button" disabled={savingCustomer} onClick={() => setEditingCustomer(false)}>Cancel</Button></div>
            </form> : <>
              <div className="customer-update-grid"><div><span>Relationship status</span><strong>{current.status === "followup" ? "Follow-up needed" : sentenceCase(current.status)}</strong></div><div><span>Last contacted</span><strong>{current.last_contact ? formatDate(current.last_contact) : "Never"}</strong></div><div><span>Rating</span><strong>{current.rating ? `${current.rating} / 5` : "Not rated"}</strong></div><div><span>Customer value</span><strong>{Number(current.value || 0).toLocaleString("en-IN")}</strong></div></div>
              <p><strong>Relationship notes:</strong> {current.notes || "No relationship summary added."}</p>
              <CustomFields fields={customerFields} values={current.custom_fields || {}} details />
            </>}
          </div>}

          {tab360 === "activity" && <div className="customer-section timeline-list">{(customer360?.timeline || []).map((item, index) => <div key={`${item.kind}-${index}`}><Badge>{item.kind}</Badge><strong>{item.title}</strong><span>{formatDateTime(item.timestamp)}</span><p>{item.body || "-"}</p></div>)}{!customer360?.timeline?.length && <div className="empty compact-empty">No activity yet.</div>}</div>}

          {tab360 === "work" && <div className="customer-section relation-list">
            <h3>Open work</h3>{(customer360?.tasks || []).map((task) => <div key={task.id}><strong>{task.title}</strong><span>{sentenceCase(task.status)} · {sentenceCase(task.priority)} · {task.due_date ? formatDate(task.due_date) : "No due date"}</span><p>{task.notes || "-"}</p></div>)}{!customer360?.tasks?.length && <div className="empty compact-empty">No customer tasks yet.</div>}
            {can(user, "customers", "update") && <form className="form-grid customer-note-form" onSubmit={addNote}><label className="field"><span>Note type</span><select value={noteForm.note_type} onChange={(event) => setNoteForm({ ...noteForm, note_type: event.target.value })}><option value="general">General</option><option value="call">Call</option><option value="meeting">Meeting</option><option value="risk">Risk</option><option value="success">Success</option></select></label><label className="field wide"><span>New note</span><textarea value={noteForm.note} onChange={(event) => setNoteForm({ ...noteForm, note: event.target.value })} required /></label><Button>Add note</Button></form>}
            <h3>Notes</h3>{(customer360?.notes || []).map((note) => <div key={note.id}><strong>{note.note_type} · {note.user_name || "CRM"}</strong><span>{formatDateTime(note.created_at)}</span><p>{note.note}</p></div>)}
          </div>}

          {tab360 === "files" && <div className="customer-section relation-list">{can(user, "customers", "update") && <form className="form-grid" onSubmit={addDocument}><label className="field wide"><span>File</span><input type="file" onChange={(event) => setDocForm({ ...docForm, file: event.target.files?.[0] || null })} required /></label><label className="field wide"><span>Description</span><input value={docForm.description} onChange={(event) => setDocForm({ ...docForm, description: event.target.value })} /></label><Button>Upload file</Button></form>}{(customer360?.documents || []).map((doc) => <div key={doc.id}><strong>{doc.file_name}</strong><span>{Number(doc.file_size || 0).toLocaleString("en-IN")} bytes</span><p>{doc.description || "-"}</p><button type="button" onClick={() => downloadDocument(doc)}>Download</button></div>)}{!customer360?.documents?.length && <div className="empty compact-empty">No files attached yet.</div>}</div>}
        </>}
      </div>}
    </Drawer>
    <Toast toast={toast} />
  </div>;
}

function categoryLabel(value) {
  return { course: "Course", internship: "Internship", client_project: "Client project" }[value] || "Customer";
}

function formatDate(value) {
  if (!value) return "-";
  const [year, month, day] = String(value).slice(0, 10).split("-").map(Number);
  return new Date(year, month - 1, day).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
}

function formatDateTime(value) {
  return value ? new Date(value).toLocaleString("en-IN", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "-";
}

function fileToBase64(file) {
  return new Promise((resolve, reject) => { const reader = new FileReader(); reader.onload = () => resolve(String(reader.result).split(",")[1]); reader.onerror = reject; reader.readAsDataURL(file); });
}

function downloadCsv(path, filename, params = {}) {
  return api.get(path, { params, responseType: "blob" }).then((response) => {
    const url = URL.createObjectURL(response.data);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  });
}
