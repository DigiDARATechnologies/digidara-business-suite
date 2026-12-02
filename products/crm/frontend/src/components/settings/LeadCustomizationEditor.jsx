import { useEffect, useMemo, useState } from "react";
import { IconAlertTriangle, IconArrowDown, IconArrowUp, IconEye, IconGripVertical, IconLock, IconPlus, IconRestore, IconTrash } from "@tabler/icons-react";
import Badge from "../UI/Badge.jsx";
import Button from "../UI/Button.jsx";
import ContextHelp from "../UI/ContextHelp.jsx";
import { AddCustomField, CustomFieldSettings } from "./CustomFieldEditor.jsx";
import CustomFields from "../shared/CustomFields.jsx";
import Modal from "../UI/Modal.jsx";
import { defaultStageType } from "../../utils/leadCustomization.js";

// What each stage means to reports, AI follow-ups and the "Why Lost" question.
const stageTypeOptions = [
  ["open", "Open", "Still being worked; counted as an open lead and gets AI follow-ups"],
  ["lost", "Lost", "Shows an optional Why Lost question; counted as lost in reports"],
  ["closed", "Closed", "Finished without a loss reason; follow-ups stop"],
];
const stageTypeOf = (status) => status.key === "won" ? "won" : status.key === "new" ? "open" : (status.type || defaultStageType(status.key));

const mandatoryKeys = ["name", "phone", "email", "source", "status", "city", "notes", "lead_type"];
const newFormMandatoryKeys = ["name", "phone", "email", "source", "status", "city", "notes"];
const excludedBuilderKeys = new Set(["lead_category", "created_at"]);
const settingsManagedOptionKeys = new Set(["course_name", "internship_name", "business_requirement"]);
const protectedStageKeys = new Set(["new", "won"]);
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
    ...field,
    key: field.key,
    label: field.label,
    type: field.type || fieldTypes[field.key] || "text",
    visible: field.visible !== false,
    required: field.required ?? mandatoryKeys.includes(field.key),
    placeholder: field.placeholder || "",
    options: [...(field.options || [])],
  };
}

export default function LeadCustomizationEditor({ value, savedValue, onChange, onSave, onDeleteForm, onCancel, onRestore, saving, canEdit }) {
  const [panel, setPanel] = useState("forms");
  const [selectedKey, setSelectedKey] = useState(value?.forms?.[0]?.key || "");
  const [newFormName, setNewFormName] = useState("");
  const [sourceName, setSourceName] = useState("");
  const [sourceError, setSourceError] = useState("");
  const [stageName, setStageName] = useState("");
  const [stageError, setStageError] = useState("");
  const [addingStage, setAddingStage] = useState(false);
  const [draggedStage, setDraggedStage] = useState(null);
  const [drag, setDrag] = useState(null);
  const [previewValues, setPreviewValues] = useState({});
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleteAssociatedData, setDeleteAssociatedData] = useState(false);
  const storedForms = value?.forms || [];
  // Inactive forms are soft-deleted: keep them in saved configuration so
  // historical records retain their form definition, but omit them from UI.
  const forms = storedForms.filter((form) => form.enabled !== false);
  const selected = forms.find((form) => form.key === selectedKey) || forms[0];
  const protectedKeys = selected?.kind === "generic" && !selected?.is_default
    ? newFormMandatoryKeys
    : value?.business_neutral ? ["name", "phone"] : mandatoryKeys;
  const selectedFields = (selected?.fields || []).filter((field) => field.active !== false);
  const archivedFields = (selected?.fields || []).filter((field) => field.active === false);
  useEffect(() => {
    if (!forms.some((form) => form.key === selectedKey)) setSelectedKey(forms[0]?.key || "");
  }, [storedForms, selectedKey]);

  const catalog = useMemo(() => {
    const byKey = new Map();
    (value?.table_columns || []).forEach((field) => {
      // Custom table columns are only display projections and do not carry the
      // full active/type metadata. Their form definition is authoritative.
      if (!excludedBuilderKeys.has(field.key) && !field.key.startsWith("cf_")) byKey.set(field.key, cloneField(field));
    });
    storedForms.flatMap((form) => form.fields || []).forEach((field) => {
      if (field.active !== false || !byKey.has(field.key)) byKey.set(field.key, cloneField(field));
    });
    return [...byKey.values()];
  }, [value?.table_columns, storedForms]);
  const available = selected ? catalog.filter((field) => field.active !== false && !selectedFields.some((item) => item.key === field.key)) : [];

  const replaceForm = (patch) => onChange({ ...value, forms: storedForms.map((form) => form.key === selected.key ? { ...form, ...patch } : form) });
  const replaceFields = (fields) => replaceForm({ fields });
  const updateField = (index, patch) => {
    const key = selectedFields[index]?.key;
    if (!key) return;
    replaceFields(selected.fields.map((field) => field.key === key ? { ...field, ...patch } : field));
  };
  const reorder = (from, to) => {
    if (from === to || from < 0 || to < 0) return;
    const fields = [...selectedFields];
    const [field] = fields.splice(from, 1);
    fields.splice(to, 0, field);
    replaceFields([...fields, ...archivedFields]);
  };
  const move = (index, offset) => {
    const target = index + offset;
    if (target >= 0 && target < selectedFields.length) reorder(index, target);
  };
  const addField = (field, index = selectedFields.length) => {
    if (!canEdit || selectedFields.some((item) => item.key === field.key)) return;
    const fields = [...selectedFields];
    fields.splice(index, 0, cloneField(field));
    replaceFields([...fields, ...archivedFields.filter((item) => item.key !== field.key)]);
  };
  const removeField = (index) => {
    const field = selectedFields[index];
    if (!field) return;
    if (protectedKeys.includes(field.key)) return;
    replaceFields(selected.fields
      .filter((item) => item.key !== field.key)
      .map((item) => item.condition?.field === field.key ? { ...item, condition: null } : item));
  };
  const addForm = () => {
    const name = newFormName.trim();
    if (!name) return;
    const key = stableFormKey(name, storedForms);
    const mandatory = newFormMandatoryKeys.map((mandatoryKey) => cloneField(catalog.find((field) => field.key === mandatoryKey) || { key: mandatoryKey, label: mandatoryKey.replaceAll("_", " ") }));
    onChange({ ...value, forms: [...storedForms, { key, name, description: "", enabled: true, kind: "generic", is_default: false, fields: mandatory }] });
    setSelectedKey(key);
    setNewFormName("");
  };
  const removeForm = (formKey = selected?.key) => {
    const target = forms.find((form) => form.key === formKey);
    if (!canEdit || forms.length <= 1 || !target) return;
    setDeleteAssociatedData(false);
    setDeleteTarget(target);
  };
  const confirmRemoveForm = async () => {
    if (!deleteTarget || saving) return;
    const nextVisibleForms = forms.filter((form) => form.key !== deleteTarget.key);
    const next = {
      ...value,
      forms: deleteAssociatedData
        ? storedForms.filter((form) => form.key !== deleteTarget.key)
        : storedForms.map((form) => form.key === deleteTarget.key ? { ...form, enabled: false } : form),
    };
    const wasPublished = savedValue?.forms?.some((form) => form.key === deleteTarget.key);
    if (!wasPublished) {
      onChange({ ...value, forms: storedForms.filter((form) => form.key !== deleteTarget.key) });
      if (selectedKey === deleteTarget.key) setSelectedKey(nextVisibleForms[0]?.key || "");
      setDeleteTarget(null);
      setDeleteAssociatedData(false);
      return;
    }
    const saved = await onDeleteForm(deleteTarget.key, deleteAssociatedData, next);
    if (!saved) return;
    if (selectedKey === deleteTarget.key) setSelectedKey(nextVisibleForms[0]?.key || "");
    setDeleteTarget(null);
    setDeleteAssociatedData(false);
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
    if (value.sources.some((source) => source.label.trim().toLowerCase() === label.toLowerCase())) {
      setSourceError("A source with this name already exists.");
      return;
    }
    setSourceError("");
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
  const removeSource = async (index) => {
    if (!canEdit || saving) return;
    const source = value.sources[index];
    if (value.sources.length <= 1) {
      setSourceError("Keep at least one lead source.");
      return;
    }
    if (source.active && !value.sources.some((item, itemIndex) => itemIndex !== index && item.active)) {
      setSourceError("Activate another source before removing the last active source.");
      return;
    }
    if (!window.confirm(`Remove ${source.label} from lead sources? Existing leads will keep their saved source.`)) return;
    setSourceError("");
    const next = { ...value, sources: value.sources.filter((_, itemIndex) => itemIndex !== index) };
    onChange(next);
    const saved = await onSave(next);
    if (!saved) onChange(value);
  };
  const addStage = () => {
    const label = stageName.trim();
    if (!label || saving) return;
    if (value.statuses.some((status) => status.label.trim().toLowerCase() === label.toLowerCase())) {
      setStageError("A pipeline stage with this name already exists.");
      return;
    }
    setStageError("");
    const key = stableFormKey(label, value.statuses);
    const next = { ...value, statuses: [...value.statuses, { key, label, type: "open" }] };
    onChange(next);
    setStageName("");
    setAddingStage(false);
  };
  const removeStage = (index) => {
    if (!canEdit || saving) return;
    const stage = value.statuses[index];
    if (protectedStageKeys.has(stage.key)) return;
    if (!window.confirm(`Remove ${stage.label} from the pipeline? Leads currently in this stage will move to New.`)) return;
    setStageError("");
    const next = { ...value, statuses: value.statuses.filter((_, itemIndex) => itemIndex !== index) };
    onChange(next);
  };
  const hasChanges = JSON.stringify(value) !== JSON.stringify(savedValue);

  return <div className="lead-customization-builder lead-form-builder">
    <div className="customization-toolbar">
      <div><div className="heading-with-help"><h3>{panel === "statuses" ? "Lead settings" : "Lead fields and forms"}</h3><ContextHelp label="Why customize leads?">Use these controls to match the CRM to the information your team collects and the steps used to convert a lead. Publishing changes updates future screens without deleting saved lead data.</ContextHelp></div><p>{panel === "statuses" ? "Build a pipeline that matches your sales process." : "Add the information your company needs. Existing records keep their saved data."}</p></div>
      <div className="customization-actions">
        <Button type="button" variant="ghost" disabled={!canEdit || saving} onClick={() => onCancel(savedValue)}>Cancel</Button>
        <Button type="button" variant="ghost" disabled={!canEdit || saving} onClick={onRestore}><IconRestore size={17} />Restore All Defaults</Button>
        <Button type="button" disabled={!canEdit || saving} onClick={() => onSave()}>{saving ? "Publishing..." : panel === "statuses" ? "Publish changes" : "Publish Lead Forms"}</Button>
      </div>
    </div>
    <div className="customization-tabs" role="tablist">
      <button type="button" data-help="Forms & Fields — Choose which questions appear when staff create or edit a lead. Create different forms for different enquiry types." className={panel === "forms" ? "active" : ""} onClick={() => setPanel("forms")}><span>Forms & Fields</span><b>{forms.length}</b></button>
      <button type="button" data-help="Table columns — Choose what information appears in the main Leads table. Hiding a column does not delete its saved data." className={panel === "table_columns" ? "active" : ""} onClick={() => setPanel("table_columns")}><span>Table columns</span><b>{value.table_columns.length}</b></button>
      <button type="button" data-help="Sources — Record where leads came from, such as WhatsApp, Instagram or referrals, so reports can show which channels work best." className={panel === "sources" ? "active" : ""} onClick={() => setPanel("sources")}><span>Sources</span><b>{value.sources.length}</b></button>
      <button type="button" data-help="Pipeline stages — Define the steps a lead moves through, from New to Won or Lost. These stages power the pipeline view and reports." className={panel === "statuses" ? "active" : ""} onClick={() => setPanel("statuses")}><span>Pipeline stages</span><b>{value.statuses.length}</b></button>
    </div>

    {panel === "forms" && selected && <div className="form-builder-shell">
      <aside className="form-builder-sidebar">
        <div className="builder-section-title"><span><strong>Form types</strong><ContextHelp label="What is a form type?">A form type is a reusable set of questions for one kind of enquiry—for example Course, Project or Product Enquiry. Staff select the right form when adding a lead.</ContextHelp></span><small>Select a form to design</small></div>
        <div className="form-type-list">{forms.map((form) => <div className={`form-type-row ${selected.key === form.key ? "active" : ""}`} key={form.key}><button type="button" className="form-type-select" onClick={() => setSelectedKey(form.key)}><span><strong>{form.name}</strong><small>{form.description || "No description"}</small></span></button>{canEdit && <button type="button" className="form-type-delete" disabled={forms.length <= 1} title={forms.length <= 1 ? "Create another form before deleting this one" : `Delete ${form.name}`} aria-label={`Delete ${form.name}`} onClick={() => removeForm(form.key)}><IconTrash size={15} /></button>}</div>)}</div>
        {canEdit && <div className="new-form-box"><input value={newFormName} onChange={(event) => setNewFormName(event.target.value)} placeholder="Example: Product Enquiry" maxLength={120} onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); addForm(); } }} /><Button type="button" onClick={addForm}><IconPlus size={16} />Create form</Button></div>}
        <div className="builder-section-title"><span><strong>Available Fields</strong><ContextHelp label="What are available fields?">These are questions that are not currently shown in the selected form. Drag one into the form, or select the plus button, when staff need to capture that information.</ContextHelp></span><small>Drag into the form</small></div>
        <AddCustomField disabled={!canEdit} onAdd={(field) => addField(field)} />
        <div className="available-field-list">{available.map((field) => <button type="button" key={field.key} onClick={() => addField(field)} {...availableDrag(field)}><IconGripVertical size={16} /><span>{field.label}</span><IconPlus size={15} /></button>)}{!available.length && <div className="empty compact-empty">All fields are in this form.</div>}</div>
      </aside>

      <main className="form-designer">
        <div className="form-identity-editor">
          <label><span>Displayed form name</span><input disabled={!canEdit} value={selected.name} maxLength={120} onChange={(event) => replaceForm({ name: event.target.value })} /></label>
          <label className="wide"><span>Description</span><input disabled={!canEdit} value={selected.description || ""} maxLength={240} placeholder="Explain when staff should use this form" onChange={(event) => replaceForm({ description: event.target.value })} /></label>
        </div>
        <div className="drag-instruction"><IconGripVertical size={19} /><span><strong>Build the form by dragging</strong><small>Drag fields from Available Fields or use the + button. Drag numbered handles to reorder.</small></span></div>
        <div className="form-field-canvas" {...dropAt(selectedFields.length)}>
          {selectedFields.map((field, index) => <article className={`form-field-card ${drag?.kind === "form" && drag.index === index ? "is-dragging" : ""}`} key={field.key} {...dropAt(index)}>
            <div className="drag-handle" aria-label={`Drag ${field.label} to reorder`} {...fieldDrag(index)}><IconGripVertical size={18} /><span>{index + 1}</span></div>
            <div className="form-field-content">
              <div className="form-field-heading"><div><code>{field.key}</code><strong>{field.label}</strong></div>{protectedKeys.includes(field.key) && <Badge tone="teal">Mandatory</Badge>}</div>
              <div className="form-field-settings">
                <label><span>Visible label</span><input disabled={!canEdit} value={field.label} maxLength={80} onChange={(event) => updateField(index, { label: event.target.value })} /></label>
                <label><span>Placeholder</span><input disabled={!canEdit || field.type === "readonly"} value={field.placeholder || ""} maxLength={120} onChange={(event) => updateField(index, { placeholder: event.target.value })} /></label>
                <label className="compact-check"><input type="checkbox" disabled={!canEdit || protectedKeys.includes(field.key)} checked={field.required} onChange={(event) => updateField(index, { required: event.target.checked })} />Required</label>
              </div>
              {field.key.startsWith("cf_") && <CustomFieldSettings field={field} fields={selectedFields} disabled={!canEdit} showRequired={false} onChange={(patch) => updateField(index, patch)} />}
              {field.type === "select" && !field.key.startsWith("cf_") && <label className="field-options-editor"><span>{settingsManagedOptionKeys.has(field.key) ? "Dropdown choices — managed in Lead Options" : "Dropdown choices — one per line"}</span><textarea disabled={!canEdit || settingsManagedOptionKeys.has(field.key)} value={(field.options || []).join("\n")} onChange={(event) => updateField(index, { options: event.target.value.split("\n").map((item) => item.trim()).filter(Boolean) })} /></label>}
            </div>
            <div className="field-card-actions"><button type="button" onClick={() => move(index, -1)} disabled={!canEdit || index === 0} aria-label={`Move ${field.label} up`}><IconArrowUp size={15} /></button><button type="button" onClick={() => move(index, 1)} disabled={!canEdit || index === selectedFields.length - 1} aria-label={`Move ${field.label} down`}><IconArrowDown size={15} /></button>{!protectedKeys.includes(field.key) && <button type="button" className="remove-field" disabled={!canEdit} onClick={() => removeField(index)}>Remove</button>}</div>
          </article>)}
        </div>
      </main>

      <aside className="form-live-preview">
        <span className="eyebrow"><IconEye size={14} />Interactive form preview</span><h3>{selected.name}</h3><p>{selected.description}</p>
        <div className="preview-form"><CustomFields fields={selectedFields.filter((field) => field.type !== "readonly")} values={previewValues} onChange={(key, next) => setPreviewValues({ ...previewValues, [key]: next })} /></div>
      </aside>
    </div>}

    <Modal open={Boolean(deleteTarget)} title={`Delete ${deleteTarget?.name || "form"}?`} onClose={() => { if (!saving) { setDeleteTarget(null); setDeleteAssociatedData(false); } }}>
      <div className="form-delete-confirmation">
        <div className="form-delete-warning"><IconAlertTriangle size={22} /><div><strong>{deleteAssociatedData ? "This will permanently delete the form and its data." : "The form will be removed from future use."}</strong><p>{deleteAssociatedData ? "Every lead created with this form and its associated CRM data will be permanently deleted. This cannot be undone." : "Existing leads, table columns and saved values will remain available. Only this form will be hidden."}</p></div></div>
        <label className="form-delete-data-option"><input type="checkbox" checked={deleteAssociatedData} onChange={(event) => setDeleteAssociatedData(event.target.checked)} /><span><strong>Also delete the form data</strong><small>Permanently delete all leads and associated records created with this form.</small></span></label>
        <div className="form-delete-actions"><Button type="button" variant="ghost" disabled={saving} onClick={() => { setDeleteTarget(null); setDeleteAssociatedData(false); }}>Cancel</Button><button type="button" className={`btn ${deleteAssociatedData ? "danger-btn" : "primary"}`} disabled={saving} onClick={confirmRemoveForm}>{saving ? "Deleting..." : deleteAssociatedData ? "Delete form and data" : "Delete form"}</button></div>
      </div>
    </Modal>

    {panel === "table_columns" && <SimpleDragList rows={value.table_columns} canEdit={canEdit} onChange={(rows) => onChange({ ...value, table_columns: rows, forms: value.forms.map((form) => ({ ...form, fields: form.fields.map((field) => field.key.startsWith("cf_") ? { ...field, show_table: rows.find((column) => column.key === field.key)?.visible ?? field.show_table } : field) })) })} mode="columns" />}
    {panel === "sources" && <div className="choice-editor source-choice-editor"><div className="drag-instruction"><IconGripVertical size={19} /><span><strong>Manage lead sources</strong><small>Add, rename, reorder or remove the choices your team sees in lead forms.</small></span></div>{canEdit && <div className="choice-add source-choice-add"><div><span>Add a new source</span><input value={sourceName} onChange={(event) => { setSourceName(event.target.value); if (sourceError) setSourceError(""); }} placeholder="Example: Instagram" maxLength={80} aria-invalid={Boolean(sourceError)} onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); addSource(); } }} />{sourceError && <small role="alert">{sourceError}</small>}</div><Button type="button" disabled={saving || !sourceName.trim()} onClick={addSource}><IconPlus size={16} />{saving ? "Saving..." : "Add source"}</Button></div>}{value.sources.map((source, index) => <div className="choice-row source-choice-row" key={source.key}><div className="drag-handle"><IconGripVertical size={18} /><span>{index + 1}</span></div><code title={source.key}>{source.key}</code><label className="choice-label"><span>Display name</span><input disabled={!canEdit} value={source.label} maxLength={80} onChange={(event) => updateChoice("sources", index, { label: event.target.value })} /></label><label className="compact-check"><input disabled={!canEdit} type="checkbox" checked={source.active} onChange={(event) => updateChoice("sources", index, { active: event.target.checked })} />Active</label><MoveButtons index={index} length={value.sources.length} disabled={!canEdit} onMove={(offset) => moveChoice("sources", index, offset)} /><button type="button" className="choice-delete" disabled={!canEdit || saving || value.sources.length <= 1} title={value.sources.length <= 1 ? "Keep at least one source" : `Remove ${source.label}`} aria-label={`Remove ${source.label}`} onClick={() => removeSource(index)}><IconTrash size={16} /></button></div>)}</div>}
    {panel === "statuses" && <div className="pipeline-settings-grid">
      <section className="pipeline-settings-panel" aria-label="Edit pipeline stages">
        <header><h4>Your pipeline stages</h4><p>Drag to reorder. Click a name to edit.</p></header>
        <div className="pipeline-stage-list">
          {value.statuses.map((status, index) => <div className={`pipeline-stage-row${draggedStage === index ? " is-dragging" : ""}`} key={status.key}
            onDragOver={(event) => { if (draggedStage !== null) event.preventDefault(); }}
            onDrop={(event) => {
              event.preventDefault();
              if (!canEdit || saving || draggedStage === null) return;
              const rows = [...value.statuses];
              const [stage] = rows.splice(draggedStage, 1);
              rows.splice(index, 0, stage);
              onChange({ ...value, statuses: rows });
              setDraggedStage(null);
            }}>
            <span className="pipeline-stage-grip" draggable={canEdit && !saving}
              onDragStart={(event) => { event.dataTransfer.effectAllowed = "move"; event.dataTransfer.setData("text/plain", status.key); setDraggedStage(index); }}
              onDragEnd={() => setDraggedStage(null)} title="Drag to reorder"><IconGripVertical size={18} /></span>
            <span className="pipeline-stage-number">{index + 1}</span>
            <div className="pipeline-stage-name"><input aria-label={`Stage ${index + 1} name`} disabled={!canEdit || saving} value={status.label} maxLength={80} onChange={(event) => updateChoice("statuses", index, { label: event.target.value })} />
              {protectedStageKeys.has(status.key) && <span className="pipeline-protected"><IconLock size={13} />Protected</span>}
            </div>
            {protectedStageKeys.has(status.key)
              ? <span className={`pipeline-stage-type fixed type-${stageTypeOf(status)}`} title={status.key === "won" ? "Won converts the lead into a customer" : "New is the starting stage"}>{status.key === "won" ? "Won" : "Open"}</span>
              : <select className={`pipeline-stage-type type-${stageTypeOf(status)}`} aria-label={`${status.label || "Stage"} type`} disabled={!canEdit || saving} value={stageTypeOf(status)} title={stageTypeOptions.find(([key]) => key === stageTypeOf(status))?.[2]} onChange={(event) => updateChoice("statuses", index, { type: event.target.value })}>{stageTypeOptions.map(([key, label, hint]) => <option key={key} value={key} title={hint}>{label}</option>)}</select>}
            <MoveButtons index={index} length={value.statuses.length} disabled={!canEdit || saving} onMove={(offset) => moveChoice("statuses", index, offset)} />
            {!protectedStageKeys.has(status.key) && <button type="button" className="pipeline-stage-remove" disabled={!canEdit || saving} title={`Remove ${status.label}`} aria-label={`Remove ${status.label}`} onClick={() => removeStage(index)}><IconTrash size={15} /></button>}
          </div>)}
        </div>
        {canEdit && (addingStage ? <div className="pipeline-stage-add">
          <input autoFocus aria-label="New stage name" value={stageName} onChange={(event) => { setStageName(event.target.value); setStageError(""); }} placeholder="Example: Proposal sent" maxLength={80} aria-invalid={Boolean(stageError)} onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); addStage(); } if (event.key === "Escape") setAddingStage(false); }} />
          <Button type="button" disabled={saving || !stageName.trim()} onClick={addStage}>Add</Button>
          <Button type="button" variant="ghost" onClick={() => setAddingStage(false)}>Cancel</Button>
          {stageError && <small role="alert">{stageError}</small>}
        </div> : <button type="button" className="pipeline-add-button" disabled={saving} onClick={() => setAddingStage(true)}><IconPlus size={18} />Add stage</button>)}
      </section>
      <section className="pipeline-settings-panel pipeline-preview" aria-label="Live pipeline preview">
        <header><h4>Live preview</h4><p>How stages appear to your team.</p></header>
        <ol>{value.statuses.map((status) => <li key={status.key} className={`type-${stageTypeOf(status)}`}><span>{status.label || "Untitled stage"}</span><small className="pipeline-preview-type">{({ open: "Open", won: "Won", lost: "Lost · asks Why Lost", closed: "Closed" })[stageTypeOf(status)]}</small>{protectedStageKeys.has(status.key) && <span className="pipeline-protected"><IconLock size={13} />Protected</span>}</li>)}</ol>
        <div className="pipeline-outcomes-note"><IconLock size={23} /><div><strong>Stage types</strong><p>Choose a type for each stage. <b>Open</b> stages count as open leads and get AI follow-ups. <b>Lost</b> stages show an optional "Why Lost" question and count as lost. <b>Closed</b> stages end follow-ups without a reason. Renaming a stage does not change its type. New and Won are fixed.</p></div></div>
      </section>
      <div className={`pipeline-publish-status${hasChanges ? " is-pending" : ""}`} role="status"><span className="pipeline-status-dot" /><strong>{hasChanges ? "Unpublished changes" : "All changes published"}</strong><span>{hasChanges ? "Your changes will be applied after publishing." : "Your team is using this pipeline."}</span></div>
    </div>}
    <div className="customization-footer-actions">
      <span>{panel === "statuses" ? "Publish to update your team's pipeline." : "Finished editing? Publish to make these lead forms available to your team."}</span>
      <Button type="button" disabled={!canEdit || saving} onClick={() => onSave()}>{saving ? "Publishing..." : panel === "statuses" ? "Publish changes" : "Publish Lead Forms"}</Button>
    </div>
  </div>;
}

function MoveButtons({ index, length, disabled, onMove }) {
  return <div className="order-buttons"><button type="button" aria-label="Move up" disabled={disabled || index === 0} onClick={() => onMove(-1)}><IconArrowUp size={14} /></button><button type="button" aria-label="Move down" disabled={disabled || index === length - 1} onClick={() => onMove(1)}><IconArrowDown size={14} /></button></div>;
}

function SimpleDragList({ rows, canEdit, onChange }) {
  const move = (index, offset) => { const target = index + offset; if (target < 0 || target >= rows.length) return; const next = [...rows]; [next[index], next[target]] = [next[target], next[index]]; onChange(next); };
  return <div className="choice-editor"><div className="drag-instruction"><IconGripVertical size={19} /><span><strong>Choose table columns</strong><small>Rename labels and control which columns are visible.</small></span></div>{rows.map((row, index) => <div className="choice-row" key={row.key}><div className="drag-handle"><IconGripVertical size={18} /><span>{index + 1}</span></div><code>{row.key}</code><label className="choice-label"><span>Column label</span><input disabled={!canEdit} value={row.label} onChange={(event) => onChange(rows.map((item, itemIndex) => itemIndex === index ? { ...item, label: event.target.value } : item))} /></label><label className="compact-check"><input type="checkbox" disabled={!canEdit || row.key === "name"} checked={row.visible} onChange={(event) => onChange(rows.map((item, itemIndex) => itemIndex === index ? { ...item, visible: event.target.checked } : item))} />Visible</label><MoveButtons index={index} length={rows.length} disabled={!canEdit} onMove={(offset) => move(index, offset)} /></div>)}</div>;
}
