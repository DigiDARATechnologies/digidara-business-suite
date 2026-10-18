import { useState } from "react";
import { IconArrowDown, IconArrowUp, IconPlus, IconTrash } from "@tabler/icons-react";
import { fieldTypes, newFieldKey, newOptionKey } from "../../utils/customFields.js";
import CustomFields from "../shared/CustomFields.jsx";
import Button from "../UI/Button.jsx";

function normalizedOptions(field) {
  if (!Array.isArray(field.options)) return [];
  return field.options.map((option) => typeof option === "string"
    ? { key: option, label: option, active: true }
    : option);
}

export function CustomFieldSettings({ field, fields, onChange, disabled, showRequired = true }) {
  const [choiceName, setChoiceName] = useState("");
  const options = normalizedOptions(field);
  const isChoiceField = ["select", "multiselect"].includes(field.type);
  const updateOption = (key, patch) => onChange({ options: options.map((option) => option.key === key ? { ...option, ...patch } : option) });
  const move = (index, offset) => {
    const next = [...options];
    [next[index], next[index + offset]] = [next[index + offset], next[index]];
    onChange({ options: next });
  };
  const addChoice = (label = choiceName) => {
    const cleanLabel = label.trim();
    if (!cleanLabel || options.some((option) => option.label.trim().toLowerCase() === cleanLabel.toLowerCase())) return;
    onChange({ options: [...options, { key: newOptionKey(), label: cleanLabel, active: true }] });
    setChoiceName("");
  };
  const addYesNo = () => {
    const existing = new Set(options.map((option) => option.label.trim().toLowerCase()));
    const additions = ["Yes", "No"]
      .filter((label) => !existing.has(label.toLowerCase()))
      .map((label) => ({ key: newOptionKey(), label, active: true }));
    if (additions.length) onChange({ options: [...options, ...additions] });
  };
  const hasYesAndNo = ["yes", "no"].every((label) => options.some((option) => option.label.trim().toLowerCase() === label));

  return <div className="custom-field-settings">
    {isChoiceField && <div className="custom-option-list">
      <div className="custom-option-heading">
        <span><strong>Dropdown choices</strong><small>Add each answer people can select.</small></span>
        <button type="button" className="choice-preset" disabled={disabled || hasYesAndNo} onClick={addYesNo}>Use Yes / No</button>
      </div>
      {!options.length && <p className="custom-option-empty">No choices yet. Add one below or use the Yes / No preset.</p>}
      {options.map((option, index) => <div className="custom-option-row" key={option.key}>
        <span className="choice-number">{index + 1}</span>
        <input aria-label={`Choice ${index + 1}`} disabled={disabled} value={option.label} onChange={(event) => updateOption(option.key, { label: event.target.value })} />
        <button type="button" title="Move up" aria-label={`Move ${option.label} up`} disabled={disabled || index === 0} onClick={() => move(index, -1)}><IconArrowUp size={15} /></button>
        <button type="button" title="Move down" aria-label={`Move ${option.label} down`} disabled={disabled || index === options.length - 1} onClick={() => move(index, 1)}><IconArrowDown size={15} /></button>
        <button type="button" className="remove-choice" title="Remove choice" aria-label={`Remove ${option.label}`} disabled={disabled} onClick={() => onChange({ options: options.filter((item) => item.key !== option.key), default: field.default === option.key ? null : field.default })}><IconTrash size={15} /></button>
      </div>)}
      <div className="custom-option-add">
        <input aria-label="New choice" disabled={disabled} value={choiceName} maxLength={80} placeholder="Type a choice, for example Yes" onChange={(event) => setChoiceName(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") { event.preventDefault(); addChoice(); } }} />
        <Button type="button" disabled={disabled || !choiceName.trim()} onClick={() => addChoice()}><IconPlus size={16} />Add</Button>
      </div>
    </div>}

    <details className="custom-field-optional">
      <summary>More settings <small>Help text, display and rules</small></summary>
      <div className="custom-field-optional-body">
        <label className="field"><span>Help text <small>Optional</small></span><input disabled={disabled} value={field.help_text || ""} onChange={(event) => onChange({ help_text: event.target.value })} /></label>
        <label className="field"><span>Section <small>Optional</small></span><input disabled={disabled} value={field.section || ""} onChange={(event) => onChange({ section: event.target.value })} /></label>
        <div className="custom-field-flags">{[["active", "Active"], ["visible", "Show in form"], ...(showRequired ? [["required", "Required"]] : []), ["show_detail", "Show in details"], ["show_table", "Table column"], ["show_filter", "Allow filtering"]].map(([key, label]) => <label key={key}><input type="checkbox" disabled={disabled} checked={Boolean(field[key])} onChange={(event) => onChange({ [key]: event.target.checked })} />{label}</label>)}</div>
        {field.type === "select" && <label><input type="checkbox" disabled={disabled} checked={Boolean(field.use_for_categories)} onChange={(event) => onChange({ use_for_categories: event.target.checked })} />Use for dashboard category breakdown</label>}
        <label className="field"><span>Default value</span>{isChoiceField
          ? <select disabled={disabled} multiple={field.type === "multiselect"} value={field.default ?? (field.type === "multiselect" ? [] : "")} onChange={(event) => onChange({ default: field.type === "multiselect" ? [...event.target.selectedOptions].map((option) => option.value) : event.target.value || null })}><option value="">No default</option>{options.filter((option) => option.active !== false).map((option) => <option value={option.key} key={option.key}>{option.label}</option>)}</select>
          : field.type === "checkbox"
            ? <select disabled={disabled} value={String(field.default ?? "")} onChange={(event) => onChange({ default: event.target.value === "" ? null : event.target.value === "true" })}><option value="">No default</option><option value="true">Checked</option><option value="false">Unchecked</option></select>
            : <input disabled={disabled} type={{ number: "number", currency: "number", date: "date", datetime: "datetime-local" }[field.type] || "text"} value={field.default ?? ""} onChange={(event) => onChange({ default: event.target.value || null })} />}</label>
        <details>
          <summary>Conditional visibility</summary>
          <label className="field"><span>Show when</span><select disabled={disabled} value={field.condition?.field || ""} onChange={(event) => onChange({ condition: event.target.value ? { field: event.target.value, operator: "equals", value: "" } : null })}><option value="">Always show</option>{fields.filter((item) => item.key !== field.key && item.active !== false).map((item) => <option key={item.key} value={item.key}>{item.label}</option>)}</select></label>
          {field.condition && <>
            <select aria-label="Condition operator" disabled={disabled} value={field.condition.operator} onChange={(event) => onChange({ condition: { ...field.condition, operator: event.target.value } })}>{["equals", "not_equals", "contains", "is_set"].map((operator) => <option value={operator} key={operator}>{operator.replaceAll("_", " ")}</option>)}</select>
            {field.condition.operator !== "is_set" && <label className="field"><span>Value</span>{["select", "multiselect"].includes(fields.find((item) => item.key === field.condition.field)?.type)
              ? <select disabled={disabled} value={field.condition.value} onChange={(event) => onChange({ condition: { ...field.condition, value: event.target.value } })}><option value="">Select choice</option>{normalizedOptions(fields.find((item) => item.key === field.condition.field) || {}).map((option) => <option value={option.key} key={option.key}>{option.label}</option>)}</select>
              : <input disabled={disabled} value={field.condition.value ?? ""} onChange={(event) => onChange({ condition: { ...field.condition, value: event.target.value } })} />}</label>}
          </>}
        </details>
      </div>
    </details>
  </div>;
}

export function AddCustomField({ onAdd, disabled }) {
  const [name, setName] = useState("");
  const [type, setType] = useState("text");
  return <div className="new-form-box">
    <label className="field"><span>New field name</span><input disabled={disabled} value={name} maxLength={80} onChange={(event) => setName(event.target.value)} placeholder="Name your field" /></label>
    <select disabled={disabled} aria-label="Field type" value={type} onChange={(event) => setType(event.target.value)}>{Object.entries(fieldTypes).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select>
    <Button type="button" disabled={disabled || !name.trim()} onClick={() => { onAdd({ key: newFieldKey(), label: name.trim(), type, active: true, visible: true, required: false, show_detail: true, show_table: false, show_filter: false, options: [], default: null }); setName(""); }}>Add custom field</Button>
  </div>;
}

export default function EntityFieldEditor({ fields, onChange, disabled }) {
  const [values, setValues] = useState({});
  const activeFields = fields.filter((field) => field.active !== false);
  const archivedFields = fields.filter((field) => field.active === false);
  const move = (index, offset) => {
    const next = [...activeFields];
    [next[index], next[index + offset]] = [next[index + offset], next[index]];
    onChange([...next, ...archivedFields]);
  };
  return <div className="custom-entity-builder"><div>
    <AddCustomField onAdd={(field) => onChange([...activeFields, field, ...archivedFields])} disabled={disabled} />
    {!activeFields.length && <p>No custom fields yet. Add only the information your company needs.</p>}
    {activeFields.map((field, index) => <section className="form-field-card custom-entity-field-card" key={field.key}><div className="form-field-content">
      <label className="field"><span>Field name · {fieldTypes[field.type]}</span><input disabled={disabled} value={field.label} onChange={(event) => onChange(fields.map((item) => item.key === field.key ? { ...item, label: event.target.value } : item))} /></label>
      <CustomFieldSettings field={field} fields={activeFields} disabled={disabled} onChange={(patch) => onChange(fields.map((item) => item.key === field.key ? { ...item, ...patch } : item))} />
      <div className="custom-entity-field-actions">
        <button type="button" disabled={disabled || index === 0} onClick={() => move(index, -1)}>Move up</button>
        <button type="button" disabled={disabled || index === activeFields.length - 1} onClick={() => move(index, 1)}>Move down</button>
        <button type="button" className="remove-field" disabled={disabled} onClick={() => onChange(fields.filter((item) => item.key !== field.key).map((item) => item.condition?.field === field.key ? { ...item, condition: null } : item))}>Remove</button>
      </div>
    </div></section>)}
  </div><aside className="form-live-preview"><h3>Live preview</h3><CustomFields fields={activeFields} values={values} onChange={(key, value) => setValues({ ...values, [key]: value })} /></aside></div>;
}
