import { useEffect, useMemo, useState } from "react";
import { IconArrowDown, IconArrowUp, IconEye, IconGripVertical, IconPlus, IconRestore } from "@tabler/icons-react";
import Badge from "../UI/Badge.jsx";
import Button from "../UI/Button.jsx";

const mandatoryKeys = ["name", "phone", "email", "source", "status", "city", "notes", "lead_type"];
const excludedBuilderKeys = new Set(["lead_category", "created_at"]);
const fieldTypes = {
  email: "email", phone: "tel", notes: "textarea", specific_requirement: "textarea", lead_type: "readonly",
  source: "source", status: "status", assigned_to: "assignee", tag: "priority", quantity_seats: "number",
  deal_value: "number", expected_close_date: "date", next_follow_up_date: "date", travel_date: "date",
  preferred_contact_time: "time", course_name: "select", internship_name: "select", business_requirement: "select",
  program_duration: "select", preferred_contact_method: "select",
};

function stableFormKey(name, forms) {
  const base = name.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "").slice(0, 34) || "lead_form";
  let key = base;
  let suffix = 2;
  while (forms.some((form) => form.key === key)) key = `${base.slice(0, 34)}_${suffix++}`;
  return key;
}

function cloneField(field) {
  return {
    key: field.key,
    label: field.label,
    type: field.type || fieldTypes[field.key] || "text",
    visible: true,
    required: mandatoryKeys.includes(field.key),
    placeholder: field.placeholder || "",
    options: [...(field.options || [])],
  };
}

export default function LeadCustomizationEditor({ value, savedValue, onChange, onSave, onCancel, onRestore, saving, canEdit }) {
  const [panel, setPanel] = useState("forms");
  const [selectedKey, setSelectedKey] = useState(value?.forms?.[0]?.key || "");
  const [newFormName, setNewFormName] = useState("");
  const [sourceName, setSourceName] = useState("");
  const [drag, setDrag] = useState(null);
  const forms = value?.forms || [];
  const selected = forms.find((form) => form.key === selectedKey) || forms[0];
  useEffect(() => {
    if (!forms.some((form) => form.key === selectedKey)) setSelectedKey(forms[0]?.key || "");
  }, [forms, selectedKey]);

  const catalog = useMemo(() => {
    const byKey = new Map();
    (value?.table_columns || []).forEach((field) => {
      if (!excludedBuilderKeys.has(field.key)) byKey.set(field.key, cloneField(field));
    });
    forms.flatMap((form) => form.fields || []).forEach((field) => byKey.set(field.key, cloneField(field)));
    return [...byKey.values()];
  }, [value?.table_columns, forms]);
  const available = selected ? catalog.filter((field) => !selected.fields.some((item) => item.key === field.key)) : [];

  const replaceForm = (patch) => onChange({ ...value, forms: forms.map((form) => form.key === selected.key ? { ...form, ...patch } : form) });
  const replaceFields = (fields) => replaceForm({ fields });
  const updateField = (index, patch) => replaceFields(selected.fields.map((field, fieldIndex) => fieldIndex === index ? { ...field, ...patch } : field));
  const reorder = (from, to) => {
    if (from === to || from < 0 || to < 0) return;
    const fields = [...selected.fields];
    const [field] = fields.splice(from, 1);
    fields.splice(to, 0, field);
    replaceFields(fields);
  };
  const move = (index, offset) => {
    const target = index + offset;
    if (target >= 0 && target < selected.fields.length) reorder(index, target);
  };
  const addField = (field, index = selected.fields.length) => {
    if (!canEdit || selected.fields.some((item) => item.key === field.key)) return;
    const fields = [...selected.fields];
    fields.splice(index, 0, cloneField(field));
    replaceFields(fields);
  };
  const removeField = (index) => {
    const field = selected.fields[index];
    if (mandatoryKeys.includes(field.key)) return;
    replaceFields(selected.fields.filter((_, fieldIndex) => fieldIndex !== index));
  };
  const addForm = () => {
    const name = newFormName.trim();
    if (!name) return;
    const key = stableFormKey(name, forms);
    const mandatory = mandatoryKeys.map((mandatoryKey) => cloneField(catalog.find((field) => field.key === mandatoryKey) || { key: mandatoryKey, label: mandatoryKey.replaceAll("_", " ") }));
    onChange({ ...value, forms: [...forms, { key, name, description: "", enabled: true, kind: "generic", is_default: false, fields: mandatory }] });
    setSelectedKey(key);
    setNewFormName("");
  };
  const fieldDrag = (index) => ({
    draggable: canEdit,
    onDragStart: (event) => { event.dataTransfer.effectAllowed = "move"; setDrag({ kind: "form", index }); },
    onDragEnd: () => setDrag(null),
  });
  const availableDrag = (field) => ({
    draggable: canEdit,
    onDragStart: (event) => { event.dataTransfer.effectAllowed = "copy"; setDrag({ kind: "available", field }); },
    onDragEnd: () => setDrag(null),
  });
  const dropAt = (index) => ({
    onDragOver: (event) => { if (drag) event.preventDefault(); },
    onDrop: (event) => {
      event.preventDefault();
      if (drag?.kind === "form") reorder(drag.index, index);
      if (drag?.kind === "available") addField(drag.field, index);
      setDrag(null);
    },
  });

  const updateChoice = (section, index, patch) => onChange({ ...value, [section]: value[section].map((item, itemIndex) => itemIndex === index ? { ...item, ...patch } : item) });
  const moveChoice = (section, index, offset) => {
    const rows = [...value[section]];
    const target = index + offset;
    if (target < 0 || target >= rows.length) return;
    [rows[index], rows[target]] = [rows[target], rows[index]];
    onChange({ ...value, [section]: rows });
  };
  const addSource = async () => {
    const label = sourceName.trim();
    if (!label || saving) return;
    const key = stableFormKey(label, value.sources);
    const next = { ...value, sources: [...value.sources, { key, label, active: true }] };
    onChange(next);
    setSourceName("");
    const saved = await onSave(next);
    if (!saved) {
      onChange(value);
      setSourceName(label);
    }
  };

  return <div className="lead-customization-builder lead-form-builder">
    <div className="customization-toolbar">
      <div><h3>Lead Forms</h3><p>Create tenant-specific forms without changing database field names or historical lead data.</p></div>
      <div className="customization-actions">
        <Button type="button" variant="ghost" disabled={!canEdit || saving} onClick={() => onCancel(savedValue)}>Cancel</Button>
        <Button type="button" variant="ghost" disabled={!canEdit || saving} onClick={onRestore}><IconRestore size={17} />Restore All Defaults</Button>
        <Button type="button" disabled={!canEdit || saving} onClick={() => onSave()}>{saving ? "Publishing..." : "Publish Lead Forms"}</Button>
      </div>
    </div>
    <div className="customization-tabs" role="tablist">
      <button type="button" className={panel === "forms" ? "active" : ""} onClick={() => setPanel("forms")}><span>Forms & Fields</span><b>{forms.length}</b></button>
      <button type="button" className={panel === "table_columns" ? "active" : ""} onClick={() => setPanel("table_columns")}><span>Table columns</span><b>{value.table_columns.length}</b></button>
      <button type="button" className={panel === "sources" ? "active" : ""} onClick={() => setPanel("sources")}><span>Sources</span><b>{value.sources.length}</b></button>
      <button type="button" className={panel === "statuses" ? "active" : ""} onClick={() => setPanel("statuses")}><span>Pipeline stages</span><b>{value.statuses.length}</b></button>
    </div>

    {panel === "forms" && selected && <div className="form-builder-shell">
      <aside className="form-builder-sidebar">
        <div className="builder-section-title"><strong>Form types</strong><small>Select a form to design</small></div>
        <div className="form-type-list">{forms.map((form) => <button type="button" key={form.key} className={selected.key === form.key ? "active" : ""} onClick={() => setSelectedKey(form.key)}><span><strong>{form.name}</strong><small>{form.description || "No description"}</small></span><Badge tone={form.enabled ? "teal" : "amber"}>{form.enabled ? "Enabled" : "Disabled"}</Badge></button>)}</div>
        {canEdit && <div className="new-form-box"><input value={newFormName} onChange={(event) => setNewFormName(event.target.value)} placeholder="Example: Product Enquiry" maxLength={120} onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); addForm(); } }} /><Button type="button" onClick={addForm}><IconPlus size={16} />Create form</Button></div>}
        <div className="builder-section-title"><strong>Available Fields</strong><small>Drag into the form</small></div>
        <div className="available-field-list">{available.map((field) => <button type="button" key={field.key} onClick={() => addField(field)} {...availableDrag(field)}><IconGripVertical size={16} /><span>{field.label}</span><IconPlus size={15} /></button>)}{!available.length && <div className="empty compact-empty">All fields are in this form.</div>}</div>
      </aside>

      <main className="form-designer">
        <div className="form-identity-editor">
          <label><span>Displayed form name</span><input disabled={!canEdit} value={selected.name} maxLength={120} onChange={(event) => replaceForm({ name: event.target.value })} /></label>
          <label className="wide"><span>Description</span><input disabled={!canEdit} value={selected.description || ""} maxLength={240} placeholder="Explain when staff should use this form" onChange={(event) => replaceForm({ description: event.target.value })} /></label>
          <label className="builder-enable"><input type="checkbox" disabled={!canEdit} checked={selected.enabled} onChange={(event) => replaceForm({ enabled: event.target.checked })} /><span>Enabled for new leads</span></label>
        </div>
        <div className="drag-instruction"><IconGripVertical size={19} /><span><strong>Build the form by dragging</strong><small>Drag fields from Available Fields or use the + button. Drag numbered handles to reorder.</small></span></div>
        <div className="form-field-canvas" {...dropAt(selected.fields.length)}>
          {selected.fields.map((field, index) => <article className={`form-field-card ${drag?.kind === "form" && drag.index === index ? "is-dragging" : ""}`} key={field.key} {...dropAt(index)}>
            <div className="drag-handle" aria-label={`Drag ${field.label} to reorder`} {...fieldDrag(index)}><IconGripVertical size={18} /><span>{index + 1}</span></div>
            <div className="form-field-content">
              <div className="form-field-heading"><div><code>{field.key}</code><strong>{field.label}</strong></div>{mandatoryKeys.includes(field.key) && <Badge tone="teal">Mandatory</Badge>}</div>
              <div className="form-field-settings">
                <label><span>Visible label</span><input disabled={!canEdit} value={field.label} maxLength={80} onChange={(event) => updateField(index, { label: event.target.value })} /></label>
                <label><span>Placeholder</span><input disabled={!canEdit || field.type === "readonly"} value={field.placeholder || ""} maxLength={120} onChange={(event) => updateField(index, { placeholder: event.target.value })} /></label>
                <label className="compact-check"><input type="checkbox" disabled={!canEdit || mandatoryKeys.includes(field.key)} checked={field.required} onChange={(event) => updateField(index, { required: event.target.checked })} />Required</label>
              </div>
              {field.type === "select" && <label className="field-options-editor"><span>Dropdown choices — one per line</span><textarea disabled={!canEdit} value={(field.options || []).join("\n")} onChange={(event) => updateField(index, { options: event.target.value.split("\n").map((item) => item.trim()).filter(Boolean) })} /></label>}
            </div>
            <div className="field-card-actions"><button type="button" onClick={() => move(index, -1)} disabled={!canEdit || index === 0} aria-label={`Move ${field.label} up`}><IconArrowUp size={15} /></button><button type="button" onClick={() => move(index, 1)} disabled={!canEdit || index === selected.fields.length - 1} aria-label={`Move ${field.label} down`}><IconArrowDown size={15} /></button>{!mandatoryKeys.includes(field.key) && <button type="button" className="remove-field" disabled={!canEdit} onClick={() => removeField(index)}>Remove</button>}</div>
          </article>)}
        </div>
      </main>

      <aside className="form-live-preview">
        <span className="eyebrow"><IconEye size={14} />Exact Add Lead preview</span><h3>{selected.name}</h3><p>{selected.description}</p>
        <div className="preview-form">{selected.fields.filter((field) => field.visible).map((field) => <label key={field.key} className={["notes", "specific_requirement"].includes(field.key) ? "wide" : ""}><span>{field.label}{field.required && field.key !== "lead_type" ? " *" : ""}</span>{field.type === "textarea" ? <div className="preview-textarea" /> : field.type === "select" ? <div>{field.placeholder || "Select option"}⌄</div> : <div>{field.type === "readonly" ? "Automatically classified" : field.placeholder}</div>}</label>)}</div>
      </aside>
    </div>}

    {panel === "table_columns" && <SimpleDragList rows={value.table_columns} canEdit={canEdit} onChange={(rows) => onChange({ ...value, table_columns: rows })} mode="columns" />}
    {panel === "sources" && <div className="choice-editor"><div className="drag-instruction"><IconGripVertical size={19} /><span><strong>Order and name lead sources</strong><small>New sources are saved immediately. Publish after renaming, reordering or changing active choices.</small></span></div>{value.sources.map((source, index) => <div className="choice-row" key={source.key}><div className="drag-handle"><IconGripVertical size={18} /><span>{index + 1}</span></div><code>{source.key}</code><label className="choice-label"><span>Display name</span><input disabled={!canEdit} value={source.label} onChange={(event) => updateChoice("sources", index, { label: event.target.value })} /></label><label className="compact-check"><input disabled={!canEdit} type="checkbox" checked={source.active} onChange={(event) => updateChoice("sources", index, { active: event.target.checked })} />Active</label><MoveButtons index={index} length={value.sources.length} disabled={!canEdit} onMove={(offset) => moveChoice("sources", index, offset)} /></div>)}{canEdit && <div className="choice-add"><input value={sourceName} onChange={(event) => setSourceName(event.target.value)} placeholder="New source name" onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); addSource(); } }} /><Button type="button" disabled={saving} onClick={addSource}><IconPlus size={16} />{saving ? "Adding..." : "Add source"}</Button></div>}</div>}
    {panel === "statuses" && <div className="choice-editor"><div className="protected-note"><strong>Automation-safe stages</strong><span>Won and Lost meanings remain protected for workflows, reports and conversions.</span></div>{value.statuses.map((status, index) => <div className="choice-row" key={status.key}><div className="drag-handle"><IconGripVertical size={18} /><span>{index + 1}</span></div><code>{status.key}</code><label className="choice-label"><span>Stage name</span><input disabled={!canEdit} value={status.label} onChange={(event) => updateChoice("statuses", index, { label: event.target.value })} /></label><div>{["won", "lost"].includes(status.key) && <Badge tone="amber">Protected</Badge>}</div><MoveButtons index={index} length={value.statuses.length} disabled={!canEdit} onMove={(offset) => moveChoice("statuses", index, offset)} /></div>)}</div>}
  </div>;
}

function MoveButtons({ index, length, disabled, onMove }) {
  return <div className="order-buttons"><button type="button" disabled={disabled || index === 0} onClick={() => onMove(-1)}><IconArrowUp size={14} /></button><button type="button" disabled={disabled || index === length - 1} onClick={() => onMove(1)}><IconArrowDown size={14} /></button></div>;
}

function SimpleDragList({ rows, canEdit, onChange }) {
  const move = (index, offset) => { const target = index + offset; if (target < 0 || target >= rows.length) return; const next = [...rows]; [next[index], next[target]] = [next[target], next[index]]; onChange(next); };
  return <div className="choice-editor"><div className="drag-instruction"><IconGripVertical size={19} /><span><strong>Choose table columns</strong><small>Rename labels and control which columns are visible.</small></span></div>{rows.map((row, index) => <div className="choice-row" key={row.key}><div className="drag-handle"><IconGripVertical size={18} /><span>{index + 1}</span></div><code>{row.key}</code><label className="choice-label"><span>Column label</span><input disabled={!canEdit} value={row.label} onChange={(event) => onChange(rows.map((item, itemIndex) => itemIndex === index ? { ...item, label: event.target.value } : item))} /></label><label className="compact-check"><input type="checkbox" disabled={!canEdit || row.key === "name"} checked={row.visible} onChange={(event) => onChange(rows.map((item, itemIndex) => itemIndex === index ? { ...item, visible: event.target.checked } : item))} />Visible</label><MoveButtons index={index} length={rows.length} disabled={!canEdit} onMove={(offset) => move(index, offset)} /></div>)}</div>;
}
